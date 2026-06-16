import os
import sys
import json
from langchain_community.embeddings import HuggingFaceBgeEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

from app.config import settings

# 读取 data 文件夹下的 chunks.json
chunks_path = settings.CHUNKS_FILE
with open(chunks_path, "r", encoding='utf-8') as f:
    chunks = json.load(f)

print(f"加载{len(chunks)}个文本片段")

embeddings = HuggingFaceBgeEmbeddings(model_name=settings.EMBEDDING_MODEL)

documents = []
for item in chunks:
    doc = Document(
        page_content=item["content"],
        metadata={
            "id": item["id"],
            "title": item["title"],
            "category": item["category"],
            "source": item["source"]
        }
    )
    documents.append(doc)

# 存到 data/chroma_db
persist_directory = settings.CHROMA_DB_DIR

# 如果目录已存在，先删除（避免旧数据干扰）
import shutil
if os.path.exists(persist_directory):
    shutil.rmtree(persist_directory)

vectorstore = Chroma.from_documents(
    documents=documents,
    embedding=embeddings,
    collection_name=settings.CHROMA_COLLECTION,
    persist_directory=persist_directory
)

print(f"✅ 向量库构建完成！共 {vectorstore._collection.count()} 条向量")
print(f"📁 存放路径: {os.path.abspath(persist_directory)}")