from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from typing import AsyncIterator, Optional, Dict
from app.config import settings


def get_llm():
    """获取 LLM 实例，始终开启 streaming 以支持 astream()"""
    return ChatOpenAI(
        model=settings.DEEPSEEK_MODEL,
        api_key=settings.DEEPSEEK_API_KEY,
        base_url=settings.DEEPSEEK_BASE_URL,
        temperature=settings.LLM_TEMPERATURE,
        streaming=True,
    )


# ====================== 流式（astream 新版）======================
async def stream_answer(query: str, contexts: list[str], history: list[Dict] = None) -> AsyncIterator[str]:
    """流式生成回答，支持上下文记忆 — 使用新版 astream() API"""
    llm = get_llm()

    context_text = "\n\n".join([f"【参考资料{i+1}】\n{ctx}" for i, ctx in enumerate(contexts)])

    history_text = ""
    if history:
        history_text = "## 历史对话\n"
        for msg in history[-6:]:
            role = "用户" if msg["role"] == "user" else "助手"
            history_text += f"{role}: {msg['content']}\n"

    system_prompt = f"""你是一个专业的健身教练助手。请基于以下参考资料回答用户的问题。

重要规则：
1. 只使用参考资料中的信息，不要编造
2. 如果参考资料不足以回答问题，明确告知用户
3. 回答要专业、安全、鼓励性
4. 使用中文回答

{history_text}

参考资料：
{context_text}
"""

    user_prompt = f"用户问题：{query}\n请给出专业回答："

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ]

    try:
        async for chunk in llm.astream(messages):
            if chunk.content:
                yield chunk.content
    except Exception as e:
        yield f"[错误：{str(e)}]"

# ====================== 非流式（完全修复）======================
def generate_answer(query: str, contexts: list[str]) -> str:
    try:
        llm = get_llm()
        
        context_text = "\n\n".join([f"【参考资料{i+1}】\n{ctx}" for i, ctx in enumerate(contexts)])
        system_prompt = """你是一个专业的健身教练助手。请基于以下参考资料回答用户的问题。
重要规则：
1. 只使用参考资料中的信息，不要编造
2. 如果参考资料不足以回答问题，明确告知用户
3. 回答要专业、安全、鼓励性
4. 使用中文回答
"""
        user_prompt = f"""
参考资料：
{context_text}
用户问题：{query}
请给出专业回答：
"""
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt)
        ]
        
        response = llm.invoke(messages)  # ✅ 非流式用 invoke
        return response.content
        
    except Exception as e:
        return f"LLM错误：{str(e)}"
    
def get_intent_llm():
    """用于意图识别的llm"""
    return ChatOpenAI(
        model=settings.DEEPSEEK_MODEL,
        api_key=settings.DEEPSEEK_API_KEY,
        base_url=settings.DEEPSEEK_BASE_URL,
        temperature=settings.INTENT_TEMPERATURE,
        streaming=False,
    )

def enhance_search_result(query:str,search_result:str) ->str:
    """用 LLM 润色搜索结果"""
    llm=get_llm()
    prompt=f"""
    请根据以下搜索结果用中文重新组织，用自然、友好的方式回答用户的问题。

    用户问题：{query}

    搜索结果：
    {search_result}

    请用中文回答，简洁明了。"""
    
    response=llm.invoke(prompt)
    return response.content