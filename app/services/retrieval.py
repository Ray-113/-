"""
增强检索模块 — BM25 + 向量 + RRF 融合 + Cross-Encoder Reranker
"""
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceBgeEmbeddings
from typing import List, Tuple, Dict
import os
import json
import numpy as np
from app.config import settings
from app.logger import logger

# ========== 全局单例 ==========
_vectorstore = None
_bm25_corpus = None       # BM25 语料
_bm25_model = None         # BM25 模型实例
_reranker = None           # Cross-Encoder Reranker


def _load_chunks():
    """加载 chunks.json，返回 (docs列表, 原文列表)"""
    chunks_path = settings.CHUNKS_FILE
    with open(chunks_path, "r", encoding="utf-8") as f:
        chunks = json.load(f)
    return chunks


def get_vectorstore():
    global _vectorstore
    if _vectorstore is None:
        embeddings = HuggingFaceBgeEmbeddings(
            model_name=settings.EMBEDDING_MODEL,
            model_kwargs={'device': settings.EMBEDDING_DEVICE},
            encode_kwargs={'normalize_embeddings': True},
        )
        _vectorstore = Chroma(
            collection_name=settings.CHROMA_COLLECTION,
            embedding_function=embeddings,
            persist_directory=settings.CHROMA_DB_DIR,
            collection_metadata={"hnsw:space": "cosine"},
        )
        logger.info("ChromaDB 向量库加载完成")
    return _vectorstore


def _get_bm25():
    """懒加载 BM25 模型"""
    global _bm25_corpus, _bm25_model
    if _bm25_model is None:
        from rank_bm25 import BM25Okapi

        chunks = _load_chunks()
        _bm25_corpus = [
            " ".join(_tokenize(c["content"])) for c in chunks
        ]
        _bm25_model = BM25Okapi([doc.split() for doc in _bm25_corpus])
        logger.info(f"BM25 索引构建完成，共 {len(_bm25_corpus)} 条")
    return _bm25_model, _bm25_corpus


def _get_reranker():
    """懒加载 Cross-Encoder Reranker"""
    global _reranker
    if _reranker is None and settings.ENABLE_RERANKER:
        try:
            from sentence_transformers import CrossEncoder
            _reranker = CrossEncoder(
                settings.RERANKER_MODEL,
                device=settings.EMBEDDING_DEVICE,
            )
            logger.info(f"Reranker 模型加载完成: {settings.RERANKER_MODEL}")
        except Exception as e:
            logger.warning(f"Reranker 加载失败，降级为纯 RRF 融合: {e}")
            _reranker = False  # 标记为不可用
    return _reranker if _reranker and _reranker is not False else None


# ========== BM25 关键词检索 ==========
def _tokenize(text: str) -> list[str]:
    """中文分词：优先 jieba，不可用时退化为字粒度"""
    try:
        import jieba
        return list(jieba.cut(text))
    except ImportError:
        # 简单按字 + 2-gram 切分
        chars = list(text)
        bigrams = [chars[i] + chars[i + 1] for i in range(len(chars) - 1)]
        return chars + bigrams


def _bm25_search(query: str, k: int) -> List[Tuple[int, float, dict]]:
    """返回 [(chunk_index, bm25_score, chunk_dict)]"""
    model, corpus = _get_bm25()
    chunks = _load_chunks()
    tokenized = " ".join(_tokenize(query))
    scores = model.get_scores(tokenized.split())

    # 选 top-k
    top_indices = np.argsort(scores)[::-1][:k]
    results = []
    max_score = scores.max() if scores.max() > 0 else 1
    for idx in top_indices:
        if scores[idx] > 0:
            results.append((int(idx), float(scores[idx] / max_score), chunks[int(idx)]))
    return results


# ========== RRF 融合 ==========
def _rrf_fusion(
    vector_results: List[Tuple[int, float, dict]],
    bm25_results: List[Tuple[int, float, dict]],
    k: int = 60,
) -> List[Tuple[dict, float]]:
    """
    Reciprocal Rank Fusion：融合两路召回的排序
    返回 [(chunk_dict, fused_score)]
    """
    rrf_scores: Dict[int, float] = {}

    for rank, (idx, score, chunk) in enumerate(vector_results):
        rrf_scores[idx] = rrf_scores.get(idx, 0) + 1.0 / (k + rank + 1)

    for rank, (idx, score, chunk) in enumerate(bm25_results):
        rrf_scores[idx] = rrf_scores.get(idx, 0) + settings.BM25_WEIGHT / (k + rank + 1)

    chunks = _load_chunks()
    sorted_items = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)
    return [(chunks[idx], score) for idx, score in sorted_items]


# ========== 主检索函数 ==========
def retrieve_knowledge(query: str, k: int = None) -> Tuple[List[str], List[Dict]]:
    """
    混合检索 + Reranker 精排
    1. 向量检索 top-RETRIEVAL_K
    2. BM25 关键词检索 top-RETRIEVAL_K
    3. RRF 融合
    4. Cross-Encoder Reranker 精排
    5. 去重 + 阈值过滤
    """
    if k is None:
        k = settings.DEFAULT_TOP_K
    retrieval_k = settings.RETRIEVAL_K

    # ---- 1. 向量检索 ----
    vectorstore = get_vectorstore()
    vec_results_raw = vectorstore.similarity_search_with_score(query, k=retrieval_k)

    chunks = _load_chunks()
    chunk_id_to_idx = {c["id"]: i for i, c in enumerate(chunks)}

    vector_indexed = []
    for doc, score in vec_results_raw:
        doc_id = doc.metadata.get("id", "")
        idx = chunk_id_to_idx.get(doc_id)
        if idx is not None:
            # cosine distance → similarity
            sim = round(max(0.0, 1.0 - score), 4) if score <= 1 else 0.0
            vector_indexed.append((idx, sim, chunks[idx]))

    # ---- 2. BM25 检索 ----
    bm25_results = _bm25_search(query, k=retrieval_k)

    # ---- 3. RRF 融合 ----
    fused = _rrf_fusion(vector_indexed, bm25_results)

    # ---- 4. Reranker 精排 ----
    reranker = _get_reranker()
    if reranker and len(fused) > k:
        pairs = [(query, chunk["content"]) for chunk, _ in fused]
        rerank_scores = reranker.predict(pairs)
        # 按 reranker 分数排序
        scored = list(zip(fused, rerank_scores))
        scored.sort(key=lambda x: x[1], reverse=True)
        fused = [(chunk, float(score)) for (chunk, _), score in scored]
        logger.debug(f"Reranker 精排完成，候选 {len(fused)} 条")

    # ---- 5. 去重 + 阈值过滤 ----
    seen_ids = set()
    contexts = []
    sources = []

    for chunk, score in fused:
        chunk_id = chunk["id"]
        if chunk_id in seen_ids:
            continue
        if score < settings.SIMILARITY_THRESHOLD:
            continue
        seen_ids.add(chunk_id)

        sources.append({
            "title": chunk.get("title"),
            "category": chunk.get("category", "通用"),
            "content": chunk["content"][:200],
            "similarity": round(float(score), 3),
        })
        contexts.append(chunk["content"])

        if len(contexts) >= k:
            break

    logger.info(f"检索完成: query='{query[:30]}...', 返回 {len(contexts)} 条, "
                f"分数范围 [{sources[0]['similarity'] if sources else 0:.3f} - "
                f"{sources[-1]['similarity'] if sources else 0:.3f}]")

    return contexts, sources