"""Offline tests: data generation, query construction, result handling and the UI.

These do NOT talk to Elasticsearch. They check the logic and the JSON we would send.
"""
import json
import sys
from pathlib import Path
from unittest import mock

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config  # noqa: E402
import generate_data  # noqa: E402
import search_lib  # noqa: E402
import setup_index  # noqa: E402


# ---------------------------------------------------------------- data generation
def test_generate_counts_and_unique_ids():
    docs, jobs = generate_data.generate(count=300, seed=1)
    assert len(docs) == 300 + 30
    assert len({d["candidate_id"] for d in docs}) == len(docs)
    assert len(jobs) == 5


def test_generation_is_deterministic():
    a, _ = generate_data.generate(count=50, seed=7)
    b, _ = generate_data.generate(count=50, seed=7)
    assert a == b


def test_planted_candidates_pass_their_jobs_filters():
    docs, jobs = generate_data.generate(count=10, seed=1)
    by_id = {d["candidate_id"]: d for d in docs}
    for job in jobs:
        assert len(job["relevant_ids"]) == 3 and len(job["decoy_ids"]) == 3
        f = job["filters"]
        for cid in job["relevant_ids"] + job["decoy_ids"]:
            d = by_id[cid]
            assert d["location"] in f["location"]
            assert d["seniority"] in f["seniority"]
            assert d["sector"] in f["sector"]


def test_decoys_contain_job_keywords_and_relevant_do_not_copy_them_all():
    docs, jobs = generate_data.generate(count=10, seed=1)
    by_id = {d["candidate_id"]: d for d in docs}
    j1 = jobs[0]
    for cid in j1["decoy_ids"]:
        text = by_id[cid]["cv_text"]
        assert "PySpark" in text and "Databricks" in text
    for cid in j1["relevant_ids"]:
        text = by_id[cid]["cv_text"]
        assert not ("PySpark" in text and "Databricks" in text)


# ---------------------------------------------------------------- mappings
def test_mapping_has_copy_to_semantic_text():
    m = setup_index.build_mappings()
    assert m["properties"]["cv_text"]["copy_to"] == "cv_semantic"
    assert m["properties"]["cv_semantic"] == {"type": "semantic_text"}


def test_mapping_pins_embedding_endpoint_when_given():
    m = setup_index.build_mappings("my-endpoint")
    assert m["properties"]["cv_semantic"]["inference_id"] == "my-endpoint"


# ---------------------------------------------------------------- filters
def test_build_filters():
    assert search_lib.build_filters() == []
    f = search_lib.build_filters(["London"], ["Senior"], ["Finance"], 5)
    assert {"terms": {"location": ["London"]}} in f
    assert {"terms": {"seniority": ["Senior"]}} in f
    assert {"terms": {"sector": ["Finance"]}} in f
    assert {"range": {"years_experience": {"gte": 5}}} in f


# ---------------------------------------------------------------- retrievers
FILTERS = search_lib.build_filters(["London"])


def test_bm25_retriever_shape():
    r = search_lib.build_retriever("bm25", "python data", FILTERS)
    q = r["standard"]["query"]["bool"]
    assert q["must"][0]["multi_match"]["query"] == "python data"
    assert q["filter"] == FILTERS


def test_semantic_retriever_shape():
    r = search_lib.build_retriever("semantic", "python data", FILTERS)
    q = r["standard"]["query"]["bool"]
    assert q["must"][0]["semantic"] == {"field": "cv_semantic", "query": "python data"}
    assert q["filter"] == FILTERS


def test_hybrid_applies_filters_to_both_children():
    r = search_lib.build_retriever("hybrid", "x", FILTERS, window=80)
    assert r["rrf"]["rank_window_size"] == 80
    children = r["rrf"]["retrievers"]
    assert len(children) == 2
    for child in children:
        assert child["standard"]["query"]["bool"]["filter"] == FILTERS


def test_rerank_wraps_hybrid_and_uses_endpoint():
    r = search_lib.build_retriever(
        "hybrid_rerank", "x", FILTERS, window=100, rerank_window=40, rerank_id="my-rerank"
    )
    t = r["text_similarity_reranker"]
    assert t["inference_id"] == "my-rerank"
    assert t["inference_text"] == "x"
    assert t["field"] == "cv_text"
    assert t["rank_window_size"] == 40
    assert "rrf" in t["retriever"]


def test_rerank_requires_endpoint():
    with pytest.raises(config.ConfigError):
        search_lib.build_retriever("hybrid_rerank", "x", FILTERS)


def test_unknown_mode():
    with pytest.raises(ValueError):
        search_lib.build_retriever("nope", "x", FILTERS)


# ---------------------------------------------------------------- run_search
class FakeES:
    def __init__(self):
        self.calls = []

    def search(self, **kwargs):
        self.calls.append(kwargs)
        return {
            "took": 12,
            "hits": {
                "hits": [
                    {
                        "_id": "C1",
                        "_score": 1.5,
                        "_source": {
                            "candidate_id": "C1", "title": "Data Engineer", "location": "London",
                            "seniority": "Senior", "sector": "Finance", "years_experience": 8,
                            "skills": ["Python"], "cv_text": "Some CV text",
                        },
                    }
                ]
            },
        }


def test_run_search_normalises_hits_and_sends_retriever():
    es = FakeES()
    res = search_lib.run_search(es, "hybrid", "python", FILTERS, size=5, index="idx")
    call = es.calls[0]
    assert call["index"] == "idx" and call["size"] == 5
    assert "rrf" in call["retriever"]
    assert res["took_ms"] == 12
    assert res["hits"][0]["id"] == "C1" and res["hits"][0]["score"] == 1.5


def test_run_search_widens_rerank_window_to_size():
    es = FakeES()
    search_lib.run_search(es, "hybrid_rerank", "python", FILTERS, size=15, rerank_window=10, rerank_id="r")
    t = es.calls[0]["retriever"]["text_similarity_reranker"]
    assert t["rank_window_size"] == 15


def test_run_search_rejects_empty_text():
    with pytest.raises(ValueError):
        search_lib.run_search(FakeES(), "bm25", "   ", [])


# ---------------------------------------------------------------- UI
def test_app_renders_and_searches_with_stubbed_backend(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    docs, jobs = generate_data.generate(count=10, seed=1)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")

    def fake_run_search(es, mode, text, filters, **kw):
        hits = [
            {"id": jobs[0]["relevant_ids"][0], "title": "Senior Data Engineer", "location": "London",
             "seniority": "Senior", "sector": "Finance", "years_experience": 8, "skills": [],
             "cv_text": "x" * 300, "score": 2.0},
            {"id": jobs[0]["decoy_ids"][0], "title": "Technical Recruiter", "location": "London",
             "seniority": "Senior", "sector": "Finance", "years_experience": 9, "skills": [],
             "cv_text": "y", "score": 1.0},
        ]
        return {"hits": hits, "took_ms": 5, "wall_ms": 20.0,
                "retriever": search_lib.build_retriever(mode, text, filters, rerank_id=kw.get("rerank_id"))}

    app_file = str(ROOT / "app.py")
    with mock.patch.object(config, "get_client", return_value=object()), \
         mock.patch.object(config, "resolve_rerank_id", return_value="rr"), \
         mock.patch.object(search_lib, "run_search", side_effect=fake_run_search):
        at = AppTest.from_file(app_file, default_timeout=30).run()
        assert not at.exception
        at.selectbox(key="job_choice").select("J1: Senior Data Engineer (Payments)").run()
        at.button(key="run").click().run()
        assert not at.exception, [e.value for e in at.exception]
        assert not at.error, [e.value for e in at.error]
        subheaders = [s.value for s in at.subheader]
        assert len(subheaders) == 4
        joined = " ".join(m.value for m in at.markdown)
        assert "planted match" in joined and "keyword decoy" in joined
