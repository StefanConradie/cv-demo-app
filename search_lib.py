"""Query builders and search runner: BM25, semantic, hybrid (RRF) and hybrid + rerank.

Everything is expressed with Elasticsearch "retrievers", so each mode is one _search call.
"""
from __future__ import annotations

import time

import config

MODES = ("bm25", "semantic", "hybrid", "hybrid_rerank")
MODE_LABELS = {
    "bm25": "1. Keyword (BM25)",
    "semantic": "2. Semantic (embeddings)",
    "hybrid": "3. Hybrid (BM25 + semantic, RRF)",
    "hybrid_rerank": "4. Hybrid + rerank",
}
DISPLAY_FIELDS = [
    "candidate_id", "title", "location", "seniority", "sector",
    "years_experience", "skills", "cv_text",
]


def build_filters(location=None, seniority=None, sector=None, min_years=None) -> list[dict]:
    """Structured filters applied before/inside each retriever (exact match, no scoring)."""
    filters: list[dict] = []
    if location:
        filters.append({"terms": {"location": list(location)}})
    if seniority:
        filters.append({"terms": {"seniority": list(seniority)}})
    if sector:
        filters.append({"terms": {"sector": list(sector)}})
    if min_years:
        filters.append({"range": {"years_experience": {"gte": int(min_years)}}})
    return filters


def bm25_retriever(text: str, filters: list[dict]) -> dict:
    return {
        "standard": {
            "query": {
                "bool": {
                    "must": [{"multi_match": {"query": text, "fields": ["title^2", "cv_text"]}}],
                    "filter": filters,
                }
            }
        }
    }


def semantic_retriever(text: str, filters: list[dict]) -> dict:
    return {
        "standard": {
            "query": {
                "bool": {
                    "must": [{"semantic": {"field": "cv_semantic", "query": text}}],
                    "filter": filters,
                }
            }
        }
    }


def hybrid_retriever(text: str, filters: list[dict], window: int = 100, rank_constant: int = 60) -> dict:
    return {
        "rrf": {
            "retrievers": [bm25_retriever(text, filters), semantic_retriever(text, filters)],
            "rank_window_size": window,
            "rank_constant": rank_constant,
        }
    }


def rerank_retriever(
    text: str,
    filters: list[dict],
    rerank_id: str,
    window: int = 100,
    rerank_window: int = 50,
) -> dict:
    return {
        "text_similarity_reranker": {
            "retriever": hybrid_retriever(text, filters, window),
            "field": "cv_text",
            "inference_id": rerank_id,
            "inference_text": text,
            "rank_window_size": rerank_window,
        }
    }


def build_retriever(
    mode: str,
    text: str,
    filters: list[dict],
    window: int = 100,
    rerank_window: int = 50,
    rerank_id: str | None = None,
) -> dict:
    if mode == "bm25":
        return bm25_retriever(text, filters)
    if mode == "semantic":
        return semantic_retriever(text, filters)
    if mode == "hybrid":
        return hybrid_retriever(text, filters, window)
    if mode == "hybrid_rerank":
        if not rerank_id:
            raise config.ConfigError("A rerank inference endpoint id is required for hybrid_rerank.")
        return rerank_retriever(text, filters, rerank_id, window, rerank_window)
    raise ValueError(f"Unknown mode: {mode}")


def run_search(
    es,
    mode: str,
    text: str,
    filters: list[dict],
    size: int = 10,
    window: int = 100,
    rerank_window: int = 50,
    rerank_id: str | None = None,
    index: str | None = None,
) -> dict:
    """Run one search and return normalised hits plus timing and the retriever JSON."""
    if not text or not text.strip():
        raise ValueError("Search text is empty.")
    # The reranker must be allowed to look at at least `size` documents.
    rerank_window = max(rerank_window, size)
    window = max(window, rerank_window)
    retriever = build_retriever(mode, text, filters, window, rerank_window, rerank_id)

    started = time.perf_counter()
    resp = es.search(
        index=index or config.INDEX_NAME,
        retriever=retriever,
        size=size,
        source_includes=DISPLAY_FIELDS,
    )
    wall_ms = (time.perf_counter() - started) * 1000

    body = resp.body if hasattr(resp, "body") else resp
    hits = []
    for h in body["hits"]["hits"]:
        src = h.get("_source", {})
        hit = {k: src.get(k) for k in DISPLAY_FIELDS}
        hit["id"] = src.get("candidate_id") or h.get("_id")
        hit["score"] = h.get("_score")
        hits.append(hit)
    return {"hits": hits, "took_ms": body.get("took"), "wall_ms": wall_ms, "retriever": retriever}
