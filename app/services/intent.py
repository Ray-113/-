#==============意图识别===================
# 判断用户输入属于哪一意图 rag（问答） file（文件） search（搜索） chat（闲聊）

from app.services.llm import get_intent_llm
from langchain_core.messages import HumanMessage, SystemMessage
from app.logger import logger

def detect_intent(user_message:str) ->str:
    """
    判断用户意图
    返回： "rag" / "file" / "search" / "chat"
    """
    llm=get_intent_llm()

    system_prompt="""
    你是一个意图分类器。判断用户输入属于哪一类，只返回以下四个词之一，不要返回其他任何内容：

- rag: 用户询问健身知识、动作要领、营养建议等（能用知识库回答的）
- file: 用户要求制定健身计划、分析身体数据、或明确提到"帮我制定计划""根据我的情况"等
- search: 用户询问天气、新闻、实时信息等知识库外的问题
- chat: 用户闲聊、打招呼、问好等

只返回一个词"""

    message=[
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_message)
    ]

    try:
        response=llm.invoke(message)
        intent=response.content.strip().lower()

        if intent in ["rag", "file", "search", "chat"]:
            return intent
        else:
            return "rag"  # 默认问答
    except Exception as e:
        logger.error(f"意图识别失败: {e}")
        return "rag"  # 默认问答
    