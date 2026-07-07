import json
import asyncio
import os
from ast import literal_eval
from fastapi import APIRouter, UploadFile, Form
from fastapi.responses import StreamingResponse
from tools.tools_select import tools
from typing import List, AsyncIterable
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain.agents import create_react_agent, AgentExecutor
from langchain.prompts import SystemMessagePromptTemplate, HumanMessagePromptTemplate
from configs.prompt import PROMPT_TEMPLATES
from configs.setting import (
    chat_model_name, api_key, base_url, TIME_OUT, TEMP_FILE_STORAGE_DIR,
    MAX_SHORT_TERM_HISTORY, MEMORY_RETRIEVE_TOP_K
)
from utils.callback import CustomAsyncIteratorCallbackHandler
from db_server.base import session
from db_server.knowledge_base_repository import list_kb_from_db
from db_server.conversation_memory_repository import (
    save_memory, get_recent_memories
)
from utils.memory_store import MemoryVectorStore, calculate_importance_score
from tools.code_interpreter import code_interpreter
from utils.load_docs import get_file_content

# 初始化 FastAPI 应用
chat_router = APIRouter(prefix="/chat", tags=["Chat 对话"])


def files_rag(files, uuid):
    # 定义存储路径
    kb_file_storage_path = os.path.join(TEMP_FILE_STORAGE_DIR, uuid)
    result = []
    # 确保存储目录存在
    os.makedirs(kb_file_storage_path, exist_ok=True)
    if files:
        for file in files:
            # 保存文件到指定路径
            file_path = os.path.join(kb_file_storage_path, file.filename)

            with open(file_path, "wb") as f:
                f.write(file.file.read())

    # 遍历目录中的所有文件并读取内容
    for filename in os.listdir(kb_file_storage_path):
        file_path = os.path.join(kb_file_storage_path, filename)
        if os.path.isfile(file_path):
            file_content = get_file_content(file_path)

            # 直接将路径和内容拼接到结果字符串
            result.append(f"document:.{file_path}\ncontent:{file_content}\n")
    return "".join(result)


def prepare_context_with_memory(
    session_id: str,
    query: str,
    history: List,
    history_len: int
) -> str:
    """
    准备包含短期记忆和长期记忆的上下文
    
    Args:
        session_id: 会话ID
        query: 当前用户查询
        history: 前端传来的历史对话（可能是多种格式）
        history_len: 保留的历史消息数量
    
    Returns:
        格式化的上下文字符串
    """
    # 1. 构建短期记忆（最近N轮对话）
    short_term_history = ""
    
    # 标准化 history 格式为字典列表
    normalized_history = []
    for msg in history:
        try:
            if isinstance(msg, dict):
                # 已经是字典格式 {role: "...", content: "..."}
                role = msg.get('role', 'unknown')
                content = msg.get('content', '') or msg.get('text', '') or str(msg)
                if role and content:
                    normalized_history.append({"role": role, "content": str(content)})
            elif isinstance(msg, list):
                # Gradio 列表格式，可能是 [user_msg, bot_msg] 或消息对象列表
                if len(msg) >= 2:
                    # 列表对格式 [user_msg, bot_msg, ...]
                    user_msg = msg[0]
                    bot_msg = msg[1] if len(msg) > 1 else None
                    
                    # 提取用户消息
                    if isinstance(user_msg, dict):
                        user_content = user_msg.get('content', '') or user_msg.get('text', '') or str(user_msg)
                    else:
                        user_content = str(user_msg) if user_msg else ""
                    
                    # 提取助手消息
                    if bot_msg:
                        if isinstance(bot_msg, dict):
                            bot_content = bot_msg.get('content', '') or bot_msg.get('text', '') or str(bot_msg)
                        else:
                            bot_content = str(bot_msg)
                    else:
                        bot_content = ""
                    
                    if user_content:
                        normalized_history.append({"role": "user", "content": str(user_content)})
                    if bot_content:
                        normalized_history.append({"role": "assistant", "content": str(bot_content)})
                else:
                    # 单个元素的列表，尝试提取
                    if len(msg) == 1 and isinstance(msg[0], dict):
                        item = msg[0]
                        role = item.get('role', 'unknown')
                        content = item.get('content', '') or item.get('text', '') or str(item)
                        if role and content:
                            normalized_history.append({"role": role, "content": str(content)})
            elif isinstance(msg, str):
                # 字符串格式，跳过（应该在调用前已解析）
                continue
        except Exception as e:
            # 如果处理某个消息时出错，跳过并继续
            print(f"处理历史消息时出错: {e}, msg类型: {type(msg)}, msg内容: {msg}")
            continue
    
    # 根据 history_len 截取
    if history_len > 0:
        normalized_history = normalized_history[-2 * history_len:]
    elif history_len == -1:
        # 如果设置为-1，使用配置的最大值
        normalized_history = normalized_history[-2 * MAX_SHORT_TERM_HISTORY:] if len(normalized_history) > 2 * MAX_SHORT_TERM_HISTORY else normalized_history
    
    # 格式化短期记忆
    for msg in normalized_history:
        if isinstance(msg, dict):
            role = msg.get('role', 'unknown')
            content = msg.get('content', '')
            if role and content:
                short_term_history += f"{role}:{content}\n\n"
    
    # 2. 处理长期记忆（保存和检索）
    long_term_context = ""
    if session_id:
        try:
            # 保存当前用户查询到数据库（即使向量化失败，也保存到数据库）
            user_importance = calculate_importance_score(query, "user")
            user_memory = save_memory(
                session=session,
                session_id=session_id,
                role="user",
                content=query,
                importance=user_importance
            )
            
            # 尝试向量化存储和检索（如果失败，只记录日志，不影响对话）
            try:
                # 初始化向量存储
                memory_store = MemoryVectorStore(session_id)
                
                # 添加到向量存储（可能会因为API余额不足失败）
                memory_store.add_memory(
                    content=query,
                    role="user",
                    memory_id=user_memory.id,
                    importance=user_importance,
                    timestamp=user_memory.timestamp
                )
                
                # 检索相关长期记忆
                relevant_memories = memory_store.search_relevant_memories(
                    query=query,
                    top_k=MEMORY_RETRIEVE_TOP_K,
                    min_score=0.5
                )
                
                if relevant_memories:
                    long_term_context = "\n\n=== 相关历史记忆 ===\n"
                    for idx, mem in enumerate(relevant_memories, 1):
                        # 避免重复包含已经在短期记忆中的内容
                        if mem['content'] not in short_term_history:
                            long_term_context += f"[记忆{idx}] {mem['role']}: {mem['content']}\n"
                    long_term_context += "\n"
            except Exception as vector_error:
                # 向量化失败（可能是API余额不足），但不影响对话继续
                error_msg = str(vector_error)
                if "account balance" in error_msg.lower() or "insufficient" in error_msg.lower():
                    print(f"⚠️ 向量化API余额不足，记忆将仅保存到数据库，不影响对话功能")
                else:
                    print(f"⚠️ 向量化存储失败（不影响对话）: {vector_error}")
        except Exception as e:
            # 数据库保存也失败时，才记录错误
            print(f"❌ 保存记忆到数据库失败: {e}")
    
    # 4. 组合上下文：长期记忆 + 短期记忆
    full_context = long_term_context + short_term_history
    
    return full_context


@chat_router.post("/agent_chat")
async def agent_chat(
        files: List[UploadFile] = None,
        query: str = Form(..., description="用户输入"),
        sys_prompt: str = Form("You are a helpful assistant.", description="系统提示"),
        history_len: int = Form(-1, description="保留历史消息的数量"),
        history: List[str] = Form([], description="历史对话"),
        temperature: float = Form(0.5, description="LLM采样温度"),
        max_tokens: int = Form(1024, description="LLM最大token数配置"),
        session_id: str = Form(None, description="会话标识"),
):
    documents = files_rag(files, session_id)
    
    # 解析 history（可能是字符串列表，需要安全解析）
    parsed_history = []
    for item in history:
        if isinstance(item, str):
            try:
                # 尝试解析字符串为 Python 对象
                parsed = literal_eval(item)
                parsed_history.append(parsed)
            except (ValueError, SyntaxError, TypeError):
                # 如果解析失败，尝试 JSON 解析
                try:
                    parsed = json.loads(item)
                    parsed_history.append(parsed)
                except (json.JSONDecodeError, TypeError):
                    # 如果都失败，跳过该项
                    continue
        elif isinstance(item, (dict, list)):
            # 已经是 Python 对象，直接添加
            parsed_history.append(item)
        else:
            # 其他类型，尝试转换为字符串再解析
            try:
                parsed = literal_eval(str(item))
                parsed_history.append(parsed)
            except:
                continue
    
    # 使用长期记忆系统准备上下文
    histories = prepare_context_with_memory(session_id, query, parsed_history, history_len)

    async def agent_chat_iterator() -> AsyncIterable[str]:
        # 使用自己定义的回调处理函数
        callback = CustomAsyncIteratorCallbackHandler()
        callbacks = [callback]

        # 定义聊天模型
        chat_model = ChatOpenAI(
            model=chat_model_name,
            api_key=api_key,
            base_url=base_url,
            temperature=temperature,
            max_tokens=max_tokens,
            streaming=True,
            callbacks=callbacks
        )

        # 定义系统提示，用于设置行为规则
        system_prompt = SystemMessagePromptTemplate.from_template(
            sys_prompt
        )

        # 定义人类提示，用于用户输入
        human_prompt = HumanMessagePromptTemplate.from_template(
            PROMPT_TEMPLATES["agent"]
        )
        # 组装成完整的 ChatPromptTemplate
        chat_prompt = ChatPromptTemplate.from_messages([system_prompt, human_prompt])

        # 创建代理
        agent = create_react_agent(chat_model, tools, chat_prompt, stop_sequence=["\nObserv"])
        agent_executor = AgentExecutor.from_agent_and_tools(
            agent=agent,
            tools=tools,
            verbose=True,
        )

        # 列出所有的知识库
        knowledgebases = list_kb_from_db(session)
        # 整理成字符串
        kbs = "".join([f"{kb['kb_name']} - {kb['kb_info']} \n" for kb in knowledgebases])
        code_interpreter.output_files, code_interpreter.output_codes = "", ""
        # 开启异步任务执行agent
        task = asyncio.create_task(
            agent_executor.acall(
                inputs={"input": query, "history": histories, "knowledgebases": kbs, "documents": documents})
        )

        # 流式输出
        full_response = ""
        agent_result = None
        error_occurred = False
        error_message = ""
        
        try:
            # 流式输出token
            async for token in callback.aiter():
                full_response += token
                response_data = {
                    "answer": token,
                }
                yield json.dumps(response_data).encode('utf-8')
        except Exception as e:
            # 流式输出过程中的错误
            error_msg = str(e)
            if "account balance" in error_msg.lower() or "insufficient" in error_msg.lower() or "403" in error_msg or "PermissionDenied" in error_msg:
                error_message = "API账户余额不足，请检查您的硅基流动账户余额并充值后重试。"
            else:
                error_message = f"流式输出错误：{error_msg[:200]}"
            error_occurred = True
        
        # 等待Agent执行完成并获取最终结果
        if not error_occurred:
            try:
                await asyncio.wait_for(task, TIME_OUT)
                agent_result = task.result()
                # 如果没有从流式输出获取到内容，从结果中获取
                if not full_response:
                    full_response = agent_result.get("output", "") if isinstance(agent_result, dict) else str(agent_result)
            except asyncio.TimeoutError:
                error_occurred = True
                error_message = "请求超时，请稍后重试"
            except Exception as e:
                error_occurred = True
                error_msg = str(e)
                # 检查是否是API余额不足的错误
                if "account balance" in error_msg.lower() or "insufficient" in error_msg.lower() or "403" in error_msg or "PermissionDenied" in error_msg:
                    error_message = "API账户余额不足\n\n请检查您的硅基流动账户余额，充值后重试。\n\n提示：当前对话已保存到数据库，但LLM调用暂时不可用。"
                else:
                    error_message = f"处理错误：{error_msg[:200]}"
        
        # 如果有错误，发送错误信息
        if error_occurred:
            yield json.dumps({"answer": f"\n\n❌ {error_message}"}).encode('utf-8')
            return
        
        # 确保有完整响应
        if not full_response and agent_result:
            full_response = agent_result.get("output", "") if isinstance(agent_result, dict) else str(agent_result)
        
        # 处理代码解释器的输出
        output_files, output_codes = code_interpreter.get_outputs()
        if output_files:
            yield json.dumps({"answer": f'\n\n{output_codes}\n\n![](http://localhost:6605{output_files})'}).encode(
                'utf-8')
        elif output_codes:
            yield json.dumps({"answer": f'\n\n{output_codes}'}).encode('utf-8')
        
        # 保存助手回复到长期记忆（在流式输出完成后）
        if session_id and full_response.strip():
            try:
                # 如果有代码输出，也包含在记忆中
                if output_codes:
                    full_response += f'\n\n代码执行结果:\n{output_codes}'
                
                assistant_importance = calculate_importance_score(full_response, "assistant")
                
                # 先保存到数据库（即使向量化失败，也保存到数据库）
                assistant_memory = save_memory(
                    session=session,
                    session_id=session_id,
                    role="assistant",
                    content=full_response,
                    importance=assistant_importance
                )
                
                # 尝试向量化存储（如果失败，只记录日志）
                try:
                    memory_store = MemoryVectorStore(session_id)
                    memory_store.add_memory(
                        content=full_response,
                        role="assistant",
                        memory_id=assistant_memory.id,
                        importance=assistant_importance,
                        timestamp=assistant_memory.timestamp
                    )
                except Exception as vector_error:
                    error_msg = str(vector_error)
                    if "account balance" in error_msg.lower() or "insufficient" in error_msg.lower():
                        print(f"⚠️ 向量化API余额不足，助手回复已保存到数据库")
                    else:
                        print(f"⚠️ 向量化存储失败: {vector_error}")
            except Exception as e:
                print(f"❌ 保存助手记忆到数据库失败: {e}")

    # 返回 StreamingResponse，以流的形式发送数据
    return StreamingResponse(agent_chat_iterator(), media_type="application/json")
