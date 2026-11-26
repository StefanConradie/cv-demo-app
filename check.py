"""Sanity check: document count, a semantic query, and (if available) the rerank endpoint."""
from __future__ import annotations

import json
from pathlib import Path

import config
import search_lib


def main() -> None:
    es = config.get_client()
    index = config.INDEX_NAME
    count = es.count(index=index)["count"]
    print(f"Index '{index}' contains {count} documents.")
    if count == 0:
        raise SystemExit("No documents. Run 'python ingest.py' first.")

    jobs = json.loads(Path("data/jobs.json").read_text(encoding="utf-8"))
    job = jobs[0]
    filters = search_lib.build_filters(**job["filters"])
    print(f"\nTest job: {job['title']}")
    for mode in ("bm25", "semantic", "hybrid"):
        res = search_lib.run_search(es, mode, job["description"], filters, size=3)
        print(f"\n[{mode}] took {res['took_ms']} ms")
        for h in res["hits"]:
            print(f"  {h['id']:12} {h['title'][:38]:38} score={h['score']:.3f}")

    try:
        rerank_id = config.resolve_rerank_id(es)
        res = search_lib.run_search(es, "hybrid_rerank", job["description"], filters, size=3, rerank_id=rerank_id)
        print(f"\n[hybrid_rerank via {rerank_id}] took {res['took_ms']} ms")
        for h in res["hits"]:
            print(f"  {h['id']:12} {h['title'][:38]:38} score={h['score']:.3f}")
    except Exception as exc:  # noqa: BLE001 - we want to show any failure plainly
        print(f"\nRerank step failed: {exc}")
        print("See README troubleshooting: 'Rerank endpoint not found'.")


if __name__ == "__main__":
    main()
