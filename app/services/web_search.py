# ==============网络搜索==============
from tavily import TavilyClient
from app.config import settings

TAVILY_API_KEY = settings.TAVILY_API_KEY
if not TAVILY_API_KEY:
    raise ValueError("请设置 TAVILY_API_KEY 环境变量")

client = TavilyClient(api_key=TAVILY_API_KEY)


def web_search(query: str, max_results: int = None) -> str:
    """
    执行网络搜索，返回整理后的结果
    """
    if max_results is None:
        max_results = settings.SEARCH_MAX_RESULTS
    try:
        response = client.search(
            query=query,
            search_depth="basic",
            max_results=max_results,
            include_answer=True,
            include_raw_content=False,
            language="zh"
        )
        

        # 提取结果
        if response.get("answer"):
            return response["answer"]
        
        results=response.get("results",[])
        if not results:
            return f"未找到关于'{query}'的相关信息"
        
        formatted=f"关于「{query}」的搜索结果：\n\n"
        for i,item in enumerate(results,1):
            title=item.get("titile","无标题")
            content=item.get("content","")[:200] #取前200字
            url=item.get("url","")
            formatted+=f"{i}. **{title}**\n   {content}\n   [来源]({url})\n\n"
        
        return  formatted
    
    except Exception as e:
        return f"搜索失败：{str(e)}"


