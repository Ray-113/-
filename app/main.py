from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import json
from fastapi.responses import StreamingResponse
from typing import Optional, List, Dict
import asyncio

from app.services.retrieval import retrieve_knowledge
from app.services.llm import stream_answer, generate_answer, get_llm
from app.services.intent import detect_intent
from app.services.file_parser import parse_uploaded_file
from app.services.web_search import web_search
from app.database import (
    init_db, create_user, get_user, save_message, load_messages,
    get_or_create_session, load_session_messages, save_message_to_session,
    get_user_state, save_user_state, clear_user_state,
    get_user_file, save_user_file
)
from app.config import settings
from app.logger import logger
from app.exceptions import AppException
from langchain_core.messages import HumanMessage

# 初始化数据库
init_db()

# 创建应用
app = FastAPI(
    title="健身知识助手 API",
    description="基于RAG的健身问答系统",
    version="1.0.0"
)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ========== 全局异常处理器 ==========
from fastapi import Request
from fastapi.responses import JSONResponse
import traceback


@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    logger.warning(f"业务异常: {exc.message}")
    return JSONResponse(
        status_code=exc.code,
        content={"error": exc.message, "detail": exc.detail} if exc.detail else {"error": exc.message},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"未捕获异常: {type(exc).__name__}: {exc}\n{traceback.format_exc()}")
    return JSONResponse(
        status_code=500,
        content={"error": "服务器内部错误，请稍后重试"},
    )

# ========== 请求/响应模型 ==========
class QuestionRequest(BaseModel):
    query: str
    k: int = 3
    user_id: Optional[int] = None
    history: Optional[List[Dict]] = None

class SourceInfo(BaseModel):
    title: str | None = None
    category: str
    content: str
    similarity: float

class QuestionResponse(BaseModel):
    answer: str
    sources: list[SourceInfo]
    has_safety_warning: bool = False

class LoginRequest(BaseModel):
    username: str
    password: str

class RegisterRequest(BaseModel):
    username: str
    password: str


# ========== 多轮任务处理函数 ==========
async def handle_plan_inquiry_stream(request: QuestionRequest, user_state: Dict):
    """流式处理多轮任务"""
    step = user_state["task_step"]
    collected = json.loads(user_state["collected_data"]) if user_state["collected_data"] else {}
    
    async def generate():
        yield json.dumps({
            "type": "metadata",
            "sourses": [],
            "has_safety_warning": False
        }, ensure_ascii=False) + "\n"
        
        if step == 0:
            # 收集目标
            collected["goal"] = request.query
            save_user_state(request.user_id, "plan_inquiry", 1, json.dumps(collected))
            msg = "好的，目标是" + request.query + "。请问你每周能训练几天？（1-7天）"
            
        elif step == 1:
            # 收集频率
            collected["frequency"] = request.query
            save_user_state(request.user_id, "plan_inquiry", 2, json.dumps(collected))
            msg = "请问你有健身经验吗？（初学者 / 有经验 / 专业）"
            
        elif step == 2:
            # 收集经验，生成计划
            collected["experience"] = request.query
            save_user_state(request.user_id, "plan_inquiry", 3, json.dumps(collected))
            
            hint = "正在为你生成健身计划，请稍候...\n\n"
            for char in hint:
                yield json.dumps({"type": "token", "data": char}, ensure_ascii=False) + "\n"
            
            user_info = f"""
用户目标：{collected.get('goal', '未指定')}
训练频率：每周 {collected.get('frequency', '未指定')} 天
健身经验：{collected.get('experience', '未指定')}
"""
            llm = get_llm()
            
            prompt = f"""你是一个专业的健身教练。请根据以下用户信息，制定一份个性化的健身计划。

用户信息：
{user_info}

请输出：
1. 身体状况评估
2. 健身目标
3. 每周训练安排（分部位/动作）
4. 饮食建议
5. 注意事项

用中文回答，结构清晰。"""

            async for chunk in llm.astream([HumanMessage(content=prompt)]):
                if chunk.content:
                    yield json.dumps({"type": "token", "data": chunk.content}, ensure_ascii=False) + "\n"

            clear_user_state(request.user_id)
            return
        
        for char in msg:
            yield json.dumps({"type": "token", "data": char}, ensure_ascii=False) + "\n"
    
    return StreamingResponse(generate(), media_type="application/json")


# ========== 普通接口 ==========
@app.post("/ask", response_model=QuestionResponse)
async def ask(request: QuestionRequest):
    try:
        intent = detect_intent(request.query)
        logger.info(f"意图: {intent}")
        
        # 闲聊
        if intent == "chat":
            llm = get_llm()
            response = llm.invoke(request.query)
            return QuestionResponse(answer=response.content, sources=[], has_safety_warning=False)
        
        # 文件意图
        if intent == "file":
            return QuestionResponse(
                answer="📄 好的，请上传您的健身相关文件（PDF/TXT），我会根据文件内容为您制定健身计划。",
                sources=[],
                has_safety_warning=False
            )
        
        # 搜索意图
        if intent == "search":
            search_result = web_search(request.query)
            llm = get_llm()
            polish_prompt = f"""请将以下搜索结果用中文重新组织，用自然、友好的方式回答用户的问题。

用户问题：{request.query}

搜索结果：
{search_result}

请用中文回答，简洁明了。"""
            response = llm.invoke(polish_prompt)
            return QuestionResponse(answer=response.content, sources=[], has_safety_warning=False)
        
        # RAG
        contexts, sources = retrieve_knowledge(request.query, k=request.k)
        if not contexts:
            return QuestionResponse(answer="抱歉，未找到相关资料。请尝试换个问法。", sources=[])
        
        safety_keywords = settings.SAFETY_KEYWORDS
        has_safety = any(k in request.query for k in safety_keywords)
        answer = generate_answer(request.query, contexts)
        if has_safety:
            answer += "\n\n⚠️ **健康提示**：健身建议仅供参考。如有疾病、伤痛或身体不适，请在专业医生或康复师指导下进行锻炼。"
        
        if request.user_id:
            await save_message(request.user_id, "user", request.query)
            await save_message(request.user_id, "assistant", answer)
        
        return QuestionResponse(answer=answer, sources=sources, has_safety_warning=has_safety)
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


# ========== 流式接口 ==========
@app.post("/stream_ask")
async def stream_ask(request: QuestionRequest):
    # 检查用户状态
    if request.user_id:
        user_state = get_user_state(request.user_id)
        
        # 正在选择方式
        if user_state and user_state.get("task_name") == "choose_method":
            if request.query == "1":
                save_user_state(request.user_id, "plan_inquiry", 0, "{}")
                async def start_inquiry():
                    yield json.dumps({"type": "metadata", "sourses": [], "has_safety_warning": False}, ensure_ascii=False) + "\n"
                    msg = "好的，我们来聊聊你的情况。请问你的健身目标是什么？（增肌 / 减脂 / 保持健康）"
                    for char in msg:
                        yield json.dumps({"type": "token", "data": char}, ensure_ascii=False) + "\n"
                return StreamingResponse(start_inquiry(), media_type="application/json")
            
            elif request.query == "2":
                clear_user_state(request.user_id)
                async def upload_prompt():
                    yield json.dumps({"type": "metadata", "sourses": [], "has_safety_warning": False}, ensure_ascii=False) + "\n"
                    msg = "好的，请上传你的文件（PDF/TXT），我会根据文件内容为你制定健身计划。"
                    for char in msg:
                        yield json.dumps({"type": "token", "data": char}, ensure_ascii=False) + "\n"
                return StreamingResponse(upload_prompt(), media_type="application/json")
            else:
                async def invalid_choice():
                    yield json.dumps({"type": "metadata", "sourses": [], "has_safety_warning": False}, ensure_ascii=False) + "\n"
                    msg = "请回复 1 或 2 选择方式：\n1️⃣ 通过对话\n2️⃣ 上传文件"
                    for char in msg:
                        yield json.dumps({"type": "token", "data": char}, ensure_ascii=False) + "\n"
                return StreamingResponse(invalid_choice(), media_type="application/json")
        
        # 正在多轮对话
        if user_state and user_state.get("task_name") == "plan_inquiry":
            return await handle_plan_inquiry_stream(request, user_state)
    
    # 正常意图识别
    intent = detect_intent(request.query)
    logger.info(f"流式接口 - 意图: {intent}")
    
    # 模糊意图引导（太短的问题）
    if intent == "rag" and len(request.query.strip()) < 4:
        async def vague_stream():
            yield json.dumps({"type": "metadata", "sourses": [], "has_safety_warning": False}, ensure_ascii=False) + "\n"
            msg = "请问你想了解健身的哪方面？\n\n- 动作要领（如：深蹲怎么练）\n- 营养知识（如：增肌怎么吃）\n- 训练计划（如：帮我制定计划）"
            for char in msg:
                yield json.dumps({"type": "token", "data": char}, ensure_ascii=False) + "\n"
        return StreamingResponse(vague_stream(), media_type="application/json")
    
    # 非 RAG 意图
    if intent != "rag":
        
        # 闲聊
        if intent == "chat":
            llm = get_llm()
            async def chat_stream():
                yield json.dumps({"type": "metadata", "sourses": [], "has_safety_warning": False}, ensure_ascii=False) + "\n"
                async for chunk in llm.astream([HumanMessage(content=request.query)]):
                    if chunk.content:
                        yield json.dumps({"type": "token", "data": chunk.content}, ensure_ascii=False) + "\n"
            return StreamingResponse(chat_stream(), media_type="application/json")
        
        # 文件意图
        if intent == "file":
            user_file = get_user_file(request.user_id) if request.user_id else None
            if user_file:
                llm = get_llm()
                prompt = f"""你是一个专业的健身教练。请根据以下用户信息，制定一份个性化的健身计划。

用户信息：
{user_file['file_content']}

请输出：
1. 身体状况评估
2. 健身目标
3. 每周训练安排（分部位/动作）
4. 饮食建议
5. 注意事项

用中文回答，结构清晰。"""
                async def file_plan_stream():
                    yield json.dumps({"type": "metadata", "sourses": [], "has_safety_warning": False}, ensure_ascii=False) + "\n"
                    async for chunk in llm.astream([HumanMessage(content=prompt)]):
                        if chunk.content:
                            yield json.dumps({"type": "token", "data": chunk.content}, ensure_ascii=False) + "\n"
                return StreamingResponse(file_plan_stream(), media_type="application/json")
            else:
                save_user_state(request.user_id, "choose_method", 0, "{}")
                async def choose_stream():
                    yield json.dumps({"type": "metadata", "sourses": [], "has_safety_warning": False}, ensure_ascii=False) + "\n"
                    msg = "好的，我来帮你制定健身计划。请选择一种方式：\n\n1️⃣ 通过对话告诉我你的情况\n2️⃣ 上传文件（PDF/TXT，包含身高、体重、目标等信息）\n\n请回复数字 1 或 2"
                    for char in msg:
                        yield json.dumps({"type": "token", "data": char}, ensure_ascii=False) + "\n"
                return StreamingResponse(choose_stream(), media_type="application/json")
        
        # 搜索意图
        if intent == "search":
            search_result = web_search(request.query)
            llm = get_llm()
            polish_prompt = f"""请将以下搜索结果用中文重新组织，用自然、友好的方式回答用户的问题。

用户问题：{request.query}

搜索结果：
{search_result}

请用中文回答，简洁明了。"""
            response = llm.invoke(polish_prompt)
            answer = response.content
            async def search_stream():
                yield json.dumps({"type": "metadata", "sourses": [], "has_safety_warning": False}, ensure_ascii=False) + "\n"
                for char in answer:
                    yield json.dumps({"type": "token", "data": char}, ensure_ascii=False) + "\n"
            return StreamingResponse(search_stream(), media_type="application/json")
    
    # RAG 意图
    contexts, sources = retrieve_knowledge(request.query, k=request.k)
    safety_keywords = settings.SAFETY_KEYWORDS
    has_safety = any(k in request.query for k in safety_keywords)
    
    if not contexts:
        async def empty_gen():
            yield json.dumps({"answer": "抱歉，未找到相关资料。请尝试换个问法。", "sourses": [], "has_safety_warning": False}, ensure_ascii=False)
        return StreamingResponse(empty_gen(), media_type="application/json")
    
    async def generate():
        yield json.dumps({"type": "metadata", "sourses": sources, "has_safety_warning": has_safety}, ensure_ascii=False) + "\n"
        async for token in stream_answer(request.query, contexts, request.history):
            yield json.dumps({"type": "token", "data": token}, ensure_ascii=False) + "\n"
        if has_safety:
            warning = "\n\n⚠️ **健康提示**：健身建议仅供参考。如有疾病、伤痛或身体不适，请在专业医生或康复师指导下锻炼。"
            for char in warning:
                yield json.dumps({"type": "token", "data": char}, ensure_ascii=False) + "\n"
    
    return StreamingResponse(generate(), media_type="application/json")


# ========== 文件解析接口 ==========
@app.post("/generate_plan")
async def generate_plan(
    file: UploadFile = File(...), 
    user_goal: str = Form(None),
    user_id: int = Form(None)
):
    import tempfile
    import os
    from langchain_core.messages import HumanMessage
    
    try:
        suffix = os.path.splitext(file.filename)[1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
        
        class FakeFile:
            name = tmp_path
        extracted_text = parse_uploaded_file(FakeFile())
        os.unlink(tmp_path)
        
        if not extracted_text:
            async def error_gen():
                yield json.dumps({"type": "error", "data": "无法解析文件，请上传 PDF 或 TXT 格式"}, ensure_ascii=False) + "\n"
            return StreamingResponse(error_gen(), media_type="application/json")
        
        if extracted_text and user_id:
            save_user_file(user_id, file.filename, extracted_text)
        
        llm = get_llm()
        
        prompt = f"""你是一个专业的健身教练。请根据以下用户信息，制定一份个性化的健身计划。

用户信息：
{extracted_text}

用户目标：{user_goal if user_goal else "根据信息自动判断"}

请输出：
1. 身体状况评估
2. 健身目标
3. 每周训练安排（分部位/动作）
4. 饮食建议
5. 注意事项

用中文回答，结构清晰。"""
        
        async def plan_stream():
            async for chunk in llm.astream([HumanMessage(content=prompt)]):
                if chunk.content:
                    yield json.dumps({"type": "token", "data": chunk.content}, ensure_ascii=False) + "\n"
        
        return StreamingResponse(plan_stream(), media_type="application/json")
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"文件上传生成计划失败: {error_msg}")
        async def error_gen():
            yield json.dumps({"type": "error", "data": error_msg}, ensure_ascii=False) + "\n"
        return StreamingResponse(error_gen(), media_type="application/json")


# ========== 账号相关接口 ==========
@app.post("/login")
async def login(req: LoginRequest):
    logger.info(f"登录请求: username={req.username}")
    user = get_user(req.username, req.password)
    if user:
        return {"success": True, "user_id": user["id"], "username": user["username"]}
    return {"success": False, "error": "用户名或密码错误"}

@app.post("/register")
async def register(req: RegisterRequest):
    user_id = create_user(req.username, req.password)
    if user_id:
        return {"success": True, "user_id": user_id, "username": req.username}
    return {"success": False, "error": "用户名已存在"}

@app.post("/get_history")
async def get_history(user_id: int):
    messages = load_messages(user_id)
    history = [{"role": msg["role"], "content": msg["content"]} for msg in messages]
    return {"success": True, "history": history}

@app.post("/save_message")
async def save_message_endpoint(user_id: int, role: str, content: str):
    await save_message(user_id, role, content)
    return {"success": True}

@app.post("/get_session_history")
async def get_session_history(user_id: int, session_name: str):
    try:
        session_id = get_or_create_session(user_id, session_name)
        messages = load_session_messages(user_id, session_id)
        return {"success": True, "session_id": session_id, "history": messages}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.post("/save_session_message")
async def save_session_message(user_id: int, session_name: str, role: str, content: str):
    try:
        session_id = get_or_create_session(user_id, session_name)
        save_message_to_session(user_id, session_id, role, content)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.post("/search")
async def search_only(request: QuestionRequest):
    contexts, sources = retrieve_knowledge(request.query, k=request.k)
    return {"sources": sources}