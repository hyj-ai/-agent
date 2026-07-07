import uuid
import os
import gradio as gr
from webui.chat_with_agent_api import chat_with_agent
from webui.knowledgebase_api import create_kb, delete_kb, upload_docs, list_kbs, update, get_kb_choices

# 禁用 Gradio 的分析功能，避免连接超时错误
os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"


# 定义一个生成唯一会话 ID 的函数
def generate_session_id():
    return str(uuid.uuid4())


# 在 Gradio 应用加载时生成新的会话ID
def on_app_load():
    session_id = generate_session_id()
    return session_id


# 自定义CSS样式
custom_css = """
/* 全局样式 */
:root {
    --primary-color: #6366f1;
    --secondary-color: #8b5cf6;
    --background: #f8fafc;
    --surface: #ffffff;
    --text-primary: #1e293b;
    --text-secondary: #64748b;
    --border: #e2e8f0;
    --shadow: 0 1px 3px 0 rgb(0 0 0 / 0.1);
    --shadow-lg: 0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -2px rgb(0 0 0 / 0.05);
}

/* 页面背景 */
body {
    background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
}

/* 主容器 */
.gradio-container {
    max-width: 1400px;
    margin: 0 auto;
    padding: 1rem;
}

/* 标签页样式 */
.tab-nav button {
    border-radius: 8px !important;
    padding: 0.75rem 1.5rem !important;
    font-weight: 500 !important;
    transition: all 0.3s ease !important;
}

.tab-nav button:hover {
    transform: translateY(-2px);
    box-shadow: var(--shadow);
}

/* 标题样式 */
.title-container {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    padding: 2rem;
    border-radius: 12px;
    margin-bottom: 1.5rem;
    box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.1);
}

.title-container h1 {
    color: white;
    margin: 0;
    font-size: 2rem;
    font-weight: 700;
}

.title-container p {
    color: rgba(255, 255, 255, 0.9);
    margin: 0.5rem 0 0 0;
    font-size: 1rem;
}

/* 侧边栏样式 */
.sidebar-panel {
    background: var(--surface);
    border-radius: 16px;
    padding: 1.5rem;
    box-shadow: var(--shadow-lg);
    border: 1px solid var(--border);
    backdrop-filter: blur(10px);
}

.section-title {
    margin-bottom: 1rem !important;
    color: var(--text-primary) !important;
    font-weight: 600 !important;
    font-size: 1.1rem !important;
    padding-bottom: 0.5rem;
    border-bottom: 2px solid var(--border);
}

/* 按钮样式 */
.primary-button {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
    border: none !important;
    color: white !important;
    font-weight: 600 !important;
    padding: 0.75rem 1.5rem !important;
    border-radius: 10px !important;
    transition: all 0.3s ease !important;
    cursor: pointer !important;
}

.primary-button:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 8px 16px rgba(102, 126, 234, 0.4) !important;
}

.primary-button:active {
    transform: translateY(0) !important;
}

.danger-button {
    background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%) !important;
}

.danger-button:hover {
    box-shadow: 0 8px 16px rgba(245, 87, 108, 0.4) !important;
}

.success-button {
    background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%) !important;
}

.success-button:hover {
    box-shadow: 0 8px 16px rgba(79, 172, 254, 0.4) !important;
}

/* 输入框样式 */
.input-enhanced {
    border-radius: 8px;
    border: 2px solid var(--border);
    transition: all 0.3s ease;
}

.input-enhanced:focus {
    border-color: var(--primary-color);
    box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.1);
}

/* 标签页样式 */
.tab-nav {
    background: var(--surface);
    border-radius: 12px;
    padding: 0.5rem;
    margin-bottom: 1.5rem;
}

/* 卡片样式 */
.card {
    background: var(--surface);
    border-radius: 16px;
    padding: 1.5rem;
    box-shadow: var(--shadow-lg);
    border: 1px solid var(--border);
    margin-bottom: 1rem;
    transition: all 0.3s ease;
}

.card:hover {
    box-shadow: 0 20px 25px -5px rgb(0 0 0 / 0.1), 0 10px 10px -5px rgb(0 0 0 / 0.04);
}

/* 聊天界面样式 */
.chatbot-container {
    background: var(--surface);
    border-radius: 16px;
    padding: 1.5rem;
    box-shadow: var(--shadow-lg);
    min-height: 680px;
    border: 1px solid var(--border);
}

/* 聊天消息样式 */
.message {
    border-radius: 12px !important;
    padding: 1rem !important;
    margin: 0.5rem 0 !important;
}

/* 输入框增强 */
textarea, input[type="text"], input[type="number"] {
    border-radius: 10px !important;
    border: 2px solid var(--border) !important;
    padding: 0.75rem 1rem !important;
    transition: all 0.3s ease !important;
}

textarea:focus, input[type="text"]:focus, input[type="number"]:focus {
    border-color: var(--primary-color) !important;
    box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.1) !important;
    outline: none !important;
}

/* 下拉框样式 */
select {
    border-radius: 10px !important;
    border: 2px solid var(--border) !important;
    padding: 0.75rem 1rem !important;
}

/* 滑块样式 */
.slider-container input[type="range"] {
    accent-color: var(--primary-color);
}

/* 复选框样式 */
input[type="checkbox"] {
    accent-color: var(--primary-color);
    width: 18px !important;
    height: 18px !important;
}

/* 滑块样式 */
.slider-container {
    padding: 0.5rem 0;
}

/* 响应式设计 */
@media (max-width: 768px) {
    .sidebar-panel {
        margin-bottom: 1rem;
    }
}
"""


with gr.Blocks(
    theme=gr.themes.Soft(
        primary_hue="indigo",
        secondary_hue="purple",
        neutral_hue="slate",
    ),
    css=custom_css,
    fill_width=True,
    fill_height=True,
    title="智能Agent对话系统",
    head="<meta name='viewport' content='width=device-width, initial-scale=1.0'>"
) as demo:
    # 使用 on_load 事件来生成会话ID
    session_state = gr.State(value=on_app_load)
    
    # 标题区域
    with gr.Row():
        with gr.Column(scale=1):
            gr.HTML("""
            <div class="title-container">
                <h1>🤖 智能Agent对话系统</h1>
                <p>基于LangChain + FastAPI的智能对话助手，集成RAG和长期记忆功能</p>
            </div>
            """)

    with gr.Tab("💬 智能对话", id="chat_tab"):
        with gr.Row(equal_height=False):
            # 左侧配置面板
            with gr.Column(scale=3, min_width=280):
                with gr.Group(elem_classes="sidebar-panel"):
                    gr.Markdown("### ⚙️ 对话设置", elem_classes="section-title")
                    
                    sys_prompt = gr.Textbox(
                        label="📝 系统提示语",
                        value="You are a helpful assistant. Answer questions in chinese !",
                        lines=3,
                        placeholder="设置AI助手的角色和回答风格...",
                        elem_classes="input-enhanced"
                    )
                    
                    history_len = gr.Slider(
                        minimum=-1,
                        maximum=10,
                        value=-1,
                        step=1,
                        label="📚 保留历史消息数量",
                        info="设置为-1表示保留全部历史（最多10轮）",
                        elem_classes="slider-container"
                    )
                    
                    with gr.Row():
                        temperature = gr.Slider(
                            minimum=0.01,
                            maximum=2.0,
                            value=0.5,
                            step=0.01,
                            label="🌡️ 温度 (Temperature)",
                            info="控制回答的随机性，值越大越随机",
                            elem_classes="slider-container"
                        )
                    
                    max_tokens = gr.Slider(
                        minimum=64,
                        maximum=2048,
                        value=512,
                        step=64,
                        label="📏 最大Token数",
                        info="控制回答的最大长度",
                        elem_classes="slider-container"
                    )
                    
                    stream = gr.Checkbox(
                        label="⚡ 启用流式输出",
                        value=True,
                        info="实时显示AI回复，提升交互体验"
                    )
                    
                    gr.Markdown("---")
                    gr.Markdown("""
                    <div style="text-align: center; color: #64748b; font-size: 0.9rem;">
                        💡 <strong>提示</strong>：支持文件上传和图片输入
                    </div>
                    """)

            # 右侧聊天区域
            with gr.Column(scale=7):
                chatbot = gr.Chatbot(
                    height=680,
                    avatar_images=(None, None),
                    show_copy_button=True,
                    elem_classes="chatbot-container",
                    container=True,
                    bubble_full_width=False,
                )
                gr.ChatInterface(
                    fn=chat_with_agent,
                    multimodal=True,
                    chatbot=chatbot,
                    submit_btn="🚀 发送",
                    retry_btn="🔄 重试",
                    undo_btn="↩️ 撤销",
                    clear_btn="🗑️ 清空",
                    additional_inputs=[
                        sys_prompt,
                        history_len,
                        temperature,
                        max_tokens,
                        stream,
                        session_state,
                    ],
                    examples=[
                        [{"text": "你好，介绍一下你自己"}],
                        [{"text": "今天北京的天气怎么样？"}],
                        [{"text": "帮我写一个Python函数来计算斐波那契数列"}],
                    ],
                )

    # 知识库操作页
    with gr.Tab("📚 知识库管理", id="kb_tab"):
        gr.Markdown("""
        <div style="text-align: center; padding: 1.5rem; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 16px; margin-bottom: 2rem; box-shadow: 0 10px 25px rgba(0,0,0,0.1);">
            <h2 style="margin: 0; color: white; font-size: 1.8rem; font-weight: 700;">📚 知识库管理系统</h2>
            <p style="color: rgba(255,255,255,0.9); margin: 0.5rem 0 0 0; font-size: 1rem;">创建和管理知识库，支持文档上传和向量化检索</p>
        </div>
        """)
        
        with gr.Row(equal_height=True):
            # 左侧：知识库创建和管理
            with gr.Column(scale=1, min_width=350):
                with gr.Column(variant="panel"):
                    gr.Markdown("### ➕ 创建知识库")
                    
                    kb_name = gr.Textbox(
                        label="📝 知识库名称",
                        placeholder="例如：技术文档、FAQ、产品手册...",
                        info="为您的知识库起一个有意义的名字"
                    )
                    
                    kb_info = gr.Textbox(
                        label="📄 知识库描述",
                        placeholder="简要描述这个知识库的内容和用途...",
                        lines=3,
                        info="帮助AI更好地理解和使用这个知识库"
                    )
                    
                    message_box = gr.Markdown(visible=False)
                    
                    create_button = gr.Button(
                        "✨ 创建知识库",
                        variant="primary",
                        size="lg",
                        scale=1
                    )
                
                gr.Markdown("")  # 添加间距
                
                with gr.Column(variant="panel"):
                    gr.Markdown("### 🗑️ 删除知识库")
                    
                    # 获取知识库列表用于初始化
                    kbs = get_kb_choices()
                    kb_name_upload_delete = gr.Dropdown(
                        label="📂 选择要删除的知识库",
                        choices=kbs,
                        interactive=True,
                        info="⚠️ 删除操作不可恢复，请谨慎操作"
                    )
                    
                    delete_button = gr.Button(
                        "🗑️ 删除知识库",
                        variant="stop",
                        size="lg",
                        scale=1
                    )

            # 右侧：文件上传和向量化
            with gr.Column(scale=1, min_width=400):
                with gr.Column(variant="panel"):
                    gr.Markdown("### 📤 上传文档")
                    
                    kb_name_upload = gr.Dropdown(
                        label="📂 选择知识库",
                        choices=kbs,
                        interactive=True,
                        info="选择要上传文档的知识库"
                    )
                    
                    file_uploaded = gr.Files(label="已选择的文件", visible=False)
                    
                    file_upload = gr.Files(
                        label="📎 选择文件",
                        file_count="multiple",
                        file_types=[".txt", ".pdf", ".docx", ".md", ".csv"],
                        height=180
                    )
                    gr.Markdown(
                        "<div style='font-size: 0.85rem; color: #64748b; margin-top: -0.5rem;'>支持多种格式：.txt, .pdf, .docx, .md, .csv 等</div>",
                        elem_classes="file-hint"
                    )
                    
                    with gr.Accordion("🔧 向量化参数设置", open=False):
                        gr.Markdown("""
                        <div style="padding: 0.5rem 0; color: #64748b; font-size: 0.9rem;">
                            调整这些参数可以影响文档的分块和检索效果
                        </div>
                        """)
                        chunk_size = gr.Slider(
                            label="📏 文本块大小 (chunk_size)",
                            value=128,
                            minimum=64,
                            maximum=800,
                            step=32,
                            info="知识库中单段文本的最大长度，推荐范围：128-512"
                        )
                        chunk_overlap = gr.Slider(
                            label="🔄 文本重叠长度 (chunk_overlap)",
                            value=20,
                            minimum=0,
                            maximum=200,
                            step=10,
                            info="相邻文本块之间的重合长度，有助于保持上下文连贯性"
                        )
                    
                    upload_message_box = gr.Markdown(visible=False)
                    
                    upload_button = gr.Button(
                        "🚀 上传并向量化",
                        variant="primary",
                        size="lg",
                        scale=1
                    )
        
        # 绑定事件
        create_button.click(
            create_kb,
            [kb_name, kb_info],
            [message_box, kb_name, kb_info]
        ).then(
            fn=list_kbs,
            outputs=[kb_name_upload, kb_name_upload_delete]
        )

        delete_button.click(
            delete_kb,
            [kb_name_upload_delete],
            [message_box]
        ).then(
            fn=list_kbs,
            outputs=[kb_name_upload, kb_name_upload_delete]
        )

        file_upload.upload(
            fn=update,
            inputs=[file_upload],
            outputs=[file_uploaded, file_upload]
        )

        upload_button.click(
            upload_docs,
            [kb_name_upload, file_uploaded, chunk_size, chunk_overlap],
            [upload_message_box, file_uploaded]
        )

# 启动应用
if __name__ == "__main__":
    demo.launch(show_error=True)
