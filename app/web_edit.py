import gradio as gr
import requests
import json
from app.config import settings
from app.logger import logger

# 后端API地址
BACKEND_URL = f"http://localhost:{settings.API_PORT}"

# ========== 账号相关函数 ==========

def do_login(username, password):
    """调用后端登录"""
    try:
        response = requests.post(
            f"{BACKEND_URL}/login",
            json={"username": username, "password": password}
        )
        data = response.json()
        if data.get("success"):
            return data["user_id"], data["username"], True, "登录成功！"
        return None, None, False, data.get("error", "登录失败")
    except Exception as e:
        return None, None, False, f"连接失败: {str(e)}"

def do_register(username, password):
    """调用后端注册"""
    try:
        response = requests.post(
            f"{BACKEND_URL}/register",
            json={"username": username, "password": password}
        )
        data = response.json()
        if data.get("success"):
            return True, "注册成功！请登录"
        return False, data.get("error", "注册失败")
    except Exception as e:
        return False, f"连接失败: {str(e)}"

def load_user_history(user_id):
    """加载用户历史记录"""
    try:
        response = requests.post(
            f"{BACKEND_URL}/get_history",
            params={"user_id": user_id}
        )
        data = response.json()
        if data.get("success"):
            return data["history"]
        return []
    except Exception as e:
        logger.warning(f"加载历史失败: {e}")
        return []

def save_message_to_backend(user_id, role, content):
    """保存消息到后端（调用 /save_message 接口）"""
    try:
        requests.post(
            f"{BACKEND_URL}/save_message",
            params={"user_id": user_id, "role": role, "content": content}
        )
    except Exception as e:
        logger.warning(f"保存消息失败: {e}")

# ========== 会话管理函数 ==========

def switch_session(session_name, user_id):
    """切换会话并加载历史"""
    if user_id is None:
        return [], "请先登录", session_name
    
    try:
        response = requests.post(
            f"{BACKEND_URL}/get_session_history",
            params={"user_id": user_id, "session_name": session_name}
        )
        data = response.json()
        logger.debug(f"后端返回会话数据: user_id={user_id}, session={session_name}")

        if data.get("success"):
            history = []
            for msg in data["history"]:
                history.append({"role": msg["role"], "content": msg["content"]})
            logger.info(f"切换会话 {session_name}，加载 {len(history)} 条消息")
            return history, "", session_name
        return [], f"加载失败: {data.get('error')}", session_name
    except Exception as e:
        return [], f"连接失败: {str(e)}", session_name

# ========== 流式聊天函数 ==========

def clear_input():
    return ""

def bot_stream(user_msg, user_id, session_name,history):
    """流式生成回答，逐字更新聊天框，支持上下文记忆"""
    if user_id is None:
        history = history or []
        history.append({"role": "assistant", "content": "请先登录"})
        yield history, ""
        return
    
    if not user_msg or not user_msg.strip():
        yield history or [], ""
        return
    
    if history is None:
        history = []
    
    # 添加用户消息（助手消息占位）
    if not history or history[-1]["role"] != "user" or history[-1]["content"] != user_msg:
        history.append({"role": "user", "content": user_msg})
        history.append({"role": "assistant", "content": ""})
    
    # 立即返回一次，显示用户消息
    yield history, ""
    
    try:
        # 构建历史消息
        history_for_backend = []
        if len(history) > 1:
            # 取所有已完成的对话（不包括最后一条占位的助手消息）
            history_for_backend = history[:-1]
        
        # 调用后端流式接口，传入历史消息
        response = requests.post(
            f"{BACKEND_URL}/stream_ask",
            json={
                "query": user_msg,
                "k": 3,
                "user_id": user_id,
                "history": history_for_backend  # 关键：传历史消息
            },
            timeout=60,
            stream=True
        )
        
        if response.status_code != 200:
            history[-1]["content"] = f"❌ 错误: {response.status_code}"
            yield history, ""
            return
        
        full_answer = ""
        sources = []
        
        # 逐行解析 SSE 数据
        for line in response.iter_lines(decode_unicode=True):
            if not line:
                continue
            
            try:
                data = json.loads(line)
                if data.get("type") == "metadata":
                    sources = data.get("sourses", [])
                    
                elif data.get("type") == "token":
                    token = data.get("data", "")
                    full_answer += token
                    # 更新最后一条消息（逐字追加）
                    history[-1]["content"] = full_answer
                    yield history, ""
                    
            except json.JSONDecodeError:
                continue
        
        # 添加引用来源
        if sources:
            source_text = "\n\n📕**参考来源：**\n"
            for src in sources[:3]:
                if src.get("title"):
                    source_text += f"- [{src['category']}] {src['title']}\n"
                else:
                    source_text += f"- [{src['category']}] 相关知识\n"
            full_answer += source_text
            history[-1]["content"] = full_answer
            yield history, ""
        
        # 保存到当前会话
        try:
            requests.post(
                f"{BACKEND_URL}/save_session_message",
                params={
                    "user_id": user_id,
                    "session_name": session_name,
                    "role": "user",
                    "content": user_msg
                }
            )
            requests.post(
                f"{BACKEND_URL}/save_session_message",
                params={
                    "user_id": user_id,
                    "session_name": session_name,
                    "role": "assistant",
                    "content": full_answer
                }
            )
        except Exception as e:
            logger.warning(f"保存会话消息失败: {e}")
        
    except Exception as e:
        history[-1]["content"] = f"❌ 请求失败: {str(e)}"
        yield history, ""

# ========== 文件上传函数 ==========

def handle_upload(file, user_id, chat_history):
    """上传文件并生成健身计划"""
    if user_id is None:
        return chat_history if chat_history is not None else []
    
    if file is None:
        return chat_history if chat_history is not None else []
    
    if chat_history is None:
        chat_history = []
    
    try:
        file_name=file.name
        with open(file, 'rb') as f:
            file_content = f.read()
        files = {"file": (file_name, file_content, "application/octet-stream")}
        response = requests.post(
            f"{BACKEND_URL}/generate_plan",
            files=files,
            data={"user_goal": "","user_id": user_id},
            timeout=120,
            stream=True
        )
        
        if response.status_code != 200:
            chat_history.append({"role": "assistant", "content": f"❌ 上传失败: {response.status_code}"})
            return chat_history
        
        full_answer = ""
        
        for line in response.iter_lines(decode_unicode=True):
            if not line:
                continue
            
            try:
                data = json.loads(line)
                if data.get("type") == "token":
                    full_answer += data.get("data", "")
                elif data.get("type") == "error":
                    chat_history.append({"role": "assistant", "content": f"❌ {data.get('data')}"})
                    return chat_history
            except json.JSONDecodeError:
                continue
        
        if full_answer:
            chat_history.append({"role": "user", "content": f"📎 上传文件: {file.name}"})
            chat_history.append({"role": "assistant", "content": full_answer})
        else:
            chat_history.append({"role": "assistant", "content": f"📄 已上传文件: {file.name}\n\n（未收到有效回答）"})
        
        return chat_history
        
    except Exception as e:
        chat_history.append({"role": "assistant", "content": f"❌ 请求失败: {str(e)}"})
        return chat_history

# ========== 界面布局 ==========

with gr.Blocks(css="""
    /* 左侧区域样式 - DeepSeek风格 */
    .left-area {
        background: #f9f9f9;
        height: 100vh;
        padding: 16px;
        border-right: 1px solid #eaeaea;
        overflow-y: auto;
        position: sticky;
        top: 0;
    }
    
    /* 历史对话按钮样式 */
    .history-btn {
        width: 100%;
        text-align: left !important;
        background: transparent !important;
        border: none !important;
        padding: 10px 12px !important;
        margin: 2px 0 !important;
        border-radius: 6px !important;
        font-size: 14px !important;
        color: #333 !important;
        justify-content: flex-start !important;
        font-weight: normal !important;
    }
    
    .history-btn:hover {
        background: #e9e9e9 !important;
    }
    
    /* 分组标题 */
    .today-label {
        font-size: 12px;
        color: #999;
        margin-top: 20px;
        margin-bottom: 6px;
        padding-left: 12px;
        font-weight: 500;
    }
    
    /* 账号信息区域 */
    #account_info {
        border: none !important;
        background: transparent !important;
        padding: 0 !important;
        margin-bottom: 12px !important;
    }
    
    #account_info label {
        font-size: 12px !important;
        color: #666 !important;
    }
    
    #account_info input {
        background: transparent !important;
        border: none !important;
        padding: 6px 0 !important;
        font-size: 14px !important;
        color: #333 !important;
    }
    
    /* 退出按钮 */
    #logout_button {
        background: transparent !important;
        border: 1px solid #ddd !important;
        color: #666 !important;
        margin-bottom: 20px !important;
        width: 100% !important;
        padding: 8px !important;
    }
    
    #logout_button:hover {
        background: #f0f0f0 !important;
    }
    
    /* 标题样式 */
    #title {
        margin: 0 0 20px 0 !important;
        font-size: 22px !important;
        font-weight: 600 !important;
    }
    
    /* 右侧主区域 - flex列布局 */
    .main-right {
        display: flex !important;
        flex-direction: column !important;
        height: 100vh !important;
        padding: 0 20px 20px 20px !important;
        background: #ffffff;
    }
    
    /* 聊天显示框 - 更大 */
    #chat_display {
        flex: 1 !important;
        margin: 20px 0 16px 0 !important;
        border: 1px solid #eaeaea !important;
        border-radius: 12px !important;
        background: #fafafa !important;
        overflow-y: auto !important;
        font-size: 15px !important;
        line-height: 1.6 !important;
        padding: 16px !important;
        box-shadow: inset 0 2px 4px rgba(0,0,0,0.02) !important;
        min-height:600px !important;
    }
    
    /* 输入区域样式 - 更紧凑 */
    .input-area {
        border: 1px solid #eaeaea;
        border-radius: 10px;
        padding: 6px 8px;
        background: white;
        flex-shrink: 0;
        box-shadow: 0 2px 6px rgba(0,0,0,0.03);
    }
    
    /* 让输入区域内的所有子元素等高等宽 */
    .input-area .gr-row {
        display: flex;
        align-items: center;
        gap: 8px;
    }
    
    /* 文件上传框样式 - 按钮形式 */
    #file_upload {
        border: 1px solid #eaeaea !important;
        border-radius: 8px !important;
        background: #f8f8f8 !important;
        height: 40px !important;
        min-width: 70px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        cursor: pointer !important;
        font-size: 13px !important;
    }
    
    #file_upload:hover {
        background: #f0f0f0 !important;
        border-color: #10a37f !important;
    }
    
    /* 隐藏文件上传的预览区域 */
    #file_upload .file-preview {
        display: none !important;
    }
    
    /* 文件上传的文字 */
    #file_upload .file-name {
        display: none !important;
    }
    
    /* 文本框样式 - 一行 */
    #user_input textarea {
        resize: none !important;
        border: 1px solid #eaeaea !important;
        border-radius: 8px !important;
        padding: 4px 6px !important;
        height: 60px !important;
        min-height: 60px !important;
        max-height: 60px !important;
        overflow-y: auto !important;
        background: #f8f8f8 !important;
        font-size: 14px !important;
        line-height: 1.5 !important;
        transition: all 0.2s !important;
    }
    
    #user_input textarea:focus {
        outline: none !important;
        border-color: #10a37f !important;
        background: white !important;
        box-shadow: 0 0 0 3px rgba(16,163,127,0.1) !important;
    }
    
    #user_input textarea::placeholder {
        color: #aaa !important;
        font-size: 14px !important;
    }
    
    /* 文本框容器 */
    #user_input {
        height: 90px !important;
        min-height: 90px !important;
        margin: 0 !important;
    }
    
    /* 发送按钮样式 */
    #submit_button {
        height: 40px !important;
        border-radius: 8px !important;
        background: #10a37f !important;
        color: white !important;
        border: none !important;
        font-size: 14px !important;
        font-weight: 500 !important;
        cursor: pointer !important;
        transition: all 0.2s !important;
        min-width: 70px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        padding: 0 16px !important;
    }
    
    #submit_button:hover {
        background: #0e8c6d !important;
        transform: translateY(-1px) !important;
        box-shadow: 0 4px 8px rgba(16,163,127,0.2) !important;
    }
    
    #submit_button:active {
        transform: translateY(0) !important;
    }
    
    /* 隐藏Gradio默认的一些边框 */
    .gr-box {
        border: none !important;
        box-shadow: none !important;
    }
    
    /* 调整整体间距 */
    body {
        margin: 0 !important;
        overflow: hidden !important;
    }
               
    /* ========== 气泡聊天样式 ========== */
    #chat_display {
        background: #f8f9fa !important;
        border-radius: 16px !important;
        padding: 16px !important;
    }
    
     /* 消息容器 */
    #chat_display .message {
    display: flex !important;
    width: 100% !important;
    margin: 2px 0 !important;
}          

    .user {
    background: #10a37f !important;
    color: white !important;
    border-radius: 18px 18px 4px 18px !important;
    padding: 8px 14px !important;
    max-width: 80% !important;
    text-align: left !important;
    box-shadow: 0 1px 2px rgba(0,0,0,0.1) !important;
    white-space: pre-wrap !important;
    word-break: break-word !important;
    line-height: 1.4 !important;
    display: inline-block !important;
    width: auto !important;
    margin-left: auto !important;
    }
    
    .bot {
    background: #e9ecef !important;
    color: #1a1a1a !important;
    border-radius: 18px 18px 18px 4px !important;
    padding: 8px 14px !important;
    max-width: 80% !important;
    text-align: left !important;
    box-shadow: 0 1px 2px rgba(0,0,0,0.1) !important;
    white-space: pre-wrap !important;
    word-break: break-word !important;
    line-height: 1.4 !important;
    display: inline-block !important;
    width: auto !important;
    margin-right: auto !important;
    }
""") as demo:
    
    # ========== 状态变量 ==========
    current_user_id = gr.State(value=None)
    current_username = gr.State(value=None)
    current_session = gr.State(value="今天")
    
    # ========== 登录面板 ==========
    with gr.Column(visible=True, elem_id="login_panel") as login_panel:
        gr.Markdown("# 💪 健身知识助手")
        gr.Markdown("请登录以继续")
        
        login_username = gr.Textbox(label="用户名", placeholder="请输入用户名")
        login_password = gr.Textbox(label="密码", type="password", placeholder="请输入密码")
        login_status = gr.Textbox(label="状态", interactive=False)
        
        with gr.Row():
            login_btn = gr.Button("登录", variant="primary")
            goto_register_btn = gr.Button("去注册")
    
    # ========== 注册面板 ==========
    with gr.Column(visible=False, elem_id="register_panel") as register_panel:
        gr.Markdown("# 📝 注册新账号")
        
        reg_username = gr.Textbox(label="用户名", placeholder="请输入用户名")
        reg_password = gr.Textbox(label="密码", type="password", placeholder="请输入密码")
        reg_confirm = gr.Textbox(label="确认密码", type="password", placeholder="请再次输入密码")
        reg_status = gr.Textbox(label="状态", interactive=False)
        
        with gr.Row():
            reg_btn = gr.Button("注册", variant="primary")
            goto_login_btn = gr.Button("返回登录")
    
    # ========== 聊天面板 ==========
    with gr.Column(visible=False, elem_id="chat_panel") as chat_panel:
        with gr.Row(elem_id="main-container"):         
            with gr.Column(scale=1, elem_classes="left-area"):    
                gr.Markdown("# 🤖ChatRay", elem_id="title")
                
                account_info = gr.Textbox(
                    label="账号信息", 
                    value="", 
                    interactive=False, 
                    elem_id="account_info",
                    container=False
                )
                
                logout_button = gr.Button("退出登录", elem_id="logout_button", variant="secondary")      
                
                gr.Markdown("### 今天", elem_classes="today-label")
                btn_today = gr.Button("💬 今天的对话", elem_id="btn_today", elem_classes="history-btn")
                
                gr.Markdown("### 更早", elem_classes="today-label")
                btn_yesterday = gr.Button("💬 昨天的对话", elem_id="btn_yesterday", elem_classes="history-btn")
                btn_last7days = gr.Button("💬 前七天的对话", elem_id="btn_last7days", elem_classes="history-btn")
                btn_earlier = gr.Button("💬 更早的对话", elem_id="btn_earlier", elem_classes="history-btn")

            with gr.Column(scale=9, elem_classes="main-right"):
                chat_display = gr.Chatbot(
                    label="聊天记录",
                    height=1000,
                    elem_id="chat_display",
                    show_label=False
                )
                
                with gr.Column(elem_classes="input-area"):
                    with gr.Row():
                        file_upload = gr.File(
                            label="📎 文件", 
                            show_label=False,
                            elem_id="file_upload",
                            file_count="single",
                            file_types=[".jpg", ".png", ".pdf", ".txt", ".docx"]
                        )
                        user_input = gr.Textbox(
                            scale=4,
                            placeholder="请输入您的问题... ",
                            lines=2,
                            max_lines=2,
                            show_label=False,
                            elem_id="user_input"
                        )
                        submit_button = gr.Button(
                            "发送", 
                            scale=1, 
                            variant="primary",
                            elem_id="submit_button"
                        )
    
    # ========== 事件绑定 ==========
    
    def handle_login(username, password):
        user_id, username_val, success, msg = do_login(username, password)
        if success:
            response = requests.post(
                f"{BACKEND_URL}/get_session_history",
                params={"user_id": user_id, "session_name": "今天"}
            )
            data = response.json()
            history = []
            if data.get("success"):
                for msg_item in data["history"]:
                    history.append({"role": msg_item["role"], "content": msg_item["content"]})
            
            return (
                user_id, username_val, history,
                gr.update(visible=False), gr.update(visible=False), gr.update(visible=True),
                f"欢迎回来，{username_val}！", "", "今天"
            )
        return (
            None, None, [],
            gr.update(visible=True), gr.update(visible=False), gr.update(visible=False),
            "", msg, "今天"
        )
    
    login_btn.click(
        handle_login,
        [login_username, login_password],
        [current_user_id, current_username, chat_display, login_panel, register_panel, chat_panel, account_info, login_status, current_session]
    )
    
    def handle_register(username, password, confirm):
        if not username or not password:
            return "用户名和密码不能为空", False
        if password != confirm:
            return "两次输入的密码不一致", False
        success, msg = do_register(username, password)
        if success:
            return msg, True
        return msg, False
    
    def switch_to_login():
        return gr.update(visible=True), gr.update(visible=False)
    
    def switch_to_register():
        return gr.update(visible=False), gr.update(visible=True)
    
    reg_btn.click(
        handle_register,
        [reg_username, reg_password, reg_confirm],
        [reg_status, reg_btn]
    )
    
    goto_register_btn.click(switch_to_register, [], [login_panel, register_panel])
    goto_login_btn.click(switch_to_login, [], [login_panel, register_panel])
    
    def handle_logout():
        return None, None, [], gr.update(visible=True), gr.update(visible=False), "已退出登录"
    
    logout_button.click(
        handle_logout,
        [],
        [current_user_id, current_username, chat_display, login_panel, chat_panel, account_info]
    )
    
    btn_today.click(
        lambda user_id: switch_session("今天", user_id),
        [current_user_id],
        [chat_display, user_input, current_session]
    )
    
    btn_yesterday.click(
        lambda user_id: switch_session("昨天", user_id),
        [current_user_id],
        [chat_display, user_input, current_session]
    )
    
    btn_last7days.click(
        lambda user_id: switch_session("前七天", user_id),
        [current_user_id],
        [chat_display, user_input, current_session]
    )
    
    btn_earlier.click(
        lambda user_id: switch_session("更早", user_id),
        [current_user_id],
        [chat_display, user_input, current_session]
    )
    
    # 流式聊天
    submit_button.click(
        fn=bot_stream,
        inputs=[user_input, current_user_id,current_session, chat_display],
        outputs=[chat_display, user_input],
        queue=True
    )
    
    user_input.submit(
        fn=bot_stream,
        inputs=[user_input, current_user_id, chat_display],
        outputs=[chat_display, user_input],
        queue=True
    )
    
    file_upload.change(
        lambda file, user_id, chat_history: handle_upload(file, user_id, chat_history),
        [file_upload, current_user_id, chat_display],
        [chat_display],
        queue=True
    )

# 开启队列
demo.queue()
demo.launch(server_name=settings.API_HOST, server_port=settings.GRADIO_PORT)