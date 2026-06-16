# verify_db.py
import os
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceBgeEmbeddings

# 看看向量库实际存在哪
db_path = "./data/chroma_db"  # 根据你的 build_index.py 里 persist_directory 实际值
print(f"检查路径: {os.path.abspath(db_path)}")
print(f"目录是否存在: {os.path.exists(db_path)}")

if os.path.exists(db_path):
    # 尝试读取
    embeddings = HuggingFaceBgeEmbeddings(model_name="BAAI/bge-small-zh")
    try:
        vectorstore = Chroma(
            collection_name="fitness_knowledge",
            embedding_function=embeddings,
            persist_directory=db_path
        )
        count = vectorstore._collection.count()
        print(f"向量库条数: {count}")
        
        # 测试检索
        results = vectorstore.similarity_search_with_score("深蹲", k=1)
        print(f"检索结果数: {len(results)}")
        if results:
            print(f"内容: {results[0][0].page_content[:100]}")
    except Exception as e:
        print(f"读取失败: {e}")
else:
    print("向量库目录不存在")