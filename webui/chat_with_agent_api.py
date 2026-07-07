# 定义后台 API 的 URL
import json
import requests

chat_with_agent_url = "http://127.0.0.1:6605/chat/agent_chat"
chat_url = "http://127.0.0.1:6605/chat/chat"


def chat_with_agent(prompt, history, sys_prompt, history_len, temperature, max_tokens, stream, session_id):
    # 处理文件数据 - 添加空值检查
    files = []
    query = ""
    
    # 检查 prompt 的类型和内容
    if isinstance(prompt, dict):
        # 处理文本内容
        query = prompt.get("text", "") or ""
        
        # 处理文件
        prompt_files = prompt.get("files")
        if prompt_files and isinstance(prompt_files, list) and len(prompt_files) > 0:
            try:
                # 构建文件列表
                for file_path in prompt_files:
                    if file_path and isinstance(file_path, dict) and "path" in file_path:
                        file_obj = open(file_path["path"], 'rb')
                        files.append(('files', file_obj))
                
                # 如果有文件，将第一个文件路径添加到查询中
                if files and prompt_files[0] and "path" in prompt_files[0]:
                    file_path_str = prompt_files[0]["path"]
                    if isinstance(file_path_str, str):
                        query += f'\n{file_path_str}'
                    elif isinstance(file_path_str, list):
                        query += f'\n' + "".join(file_path_str)
            except (TypeError, KeyError, FileNotFoundError, IOError) as e:
                print(f"处理文件时出错: {e}")
                files = []
    elif isinstance(prompt, str):
        query = prompt
    else:
        query = str(prompt) if prompt else ""
    
    # 确保 query 不为空
    if not query:
        query = ""
    
    # 处理 history 格式 - 转换为可序列化的格式
    formatted_history = []
    for h in history:
        if isinstance(h, dict):
            # 字典格式，直接添加
            formatted_history.append(str(h))
        elif isinstance(h, list):
            # 列表格式（可能是 [user_msg, bot_msg]），转换为字符串
            formatted_history.append(str(h))
        else:
            # 其他格式，转换为字符串
            formatted_history.append(str(h))
    
    # 构建请求数据
    data = {
        "query": query,
        "sys_prompt": sys_prompt,
        "history_len": history_len,
        "history": formatted_history,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "session_id": session_id,
    }

    # 发送请求到 FastAPI 后端
    try:
        # 如果 files 为空，不传递 files 参数
        if files:
            response = requests.post(chat_with_agent_url, files=files, data=data, stream=True)
        else:
            response = requests.post(chat_with_agent_url, data=data, stream=True)
            
        if response.status_code == 200:
            chunks = ""
            if stream:
                for chunk in response.iter_content(chunk_size=None, decode_unicode=True):
                    if chunk:
                        try:
                            data = json.loads(chunk)
                            chunks += data.get('answer', '')
                            yield chunks
                        except json.JSONDecodeError:
                            continue
            else:
                for chunk in response.iter_content(chunk_size=None, decode_unicode=True):
                    try:
                        data = json.loads(chunk)
                        chunks += data.get('answer', '')
                    except json.JSONDecodeError:
                        continue
                yield chunks
        else:
            yield "请求失败，请检查后台服务器是否正常运行。"
    except Exception as e:
        yield f"发生错误：{e}"
    finally:
        # 确保文件被关闭
        for _, file_obj in files:
            try:
                if hasattr(file_obj, 'close'):
                    file_obj.close()
            except:
                pass
