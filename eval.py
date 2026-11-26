"""Mini benchmark on the planted test cases: how well does each search mode surface the right CVs?

For every job we count, in the top-K results, how many of the 3 genuinely relevant CVs appear
and how many of the 3 keyword-stuffed decoys appear. Synthetic data: use it to understand the
techniques, not to predict accuracy on real CVs.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import config
import search_lib


def score_run(hits: list[dict], relevant: set[str], decoys: set[str]) -> dict:
    ids = [h["id"] for h in hits]
    first_rel = next((i + 1 for i, cid in enumerate(ids) if cid in relevant), None)
    return {
        "rel": sum(1 for cid in ids if cid in relevant),
        "decoy": sum(1 for cid in ids if cid in decoys),
        "first_rel": first_rel,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--k", type=int, default=10, help="top-K to inspect (default 10)")
    args = parser.parse_args()

    es = config.get_client()
    jobs = json.loads(Path("data/jobs.json").read_text(encoding="utf-8"))
    try:
        rerank_id = config.resolve_rerank_id(es)
    except config.ConfigError as exc:
        print(f"(skipping rerank mode: {exc})")
        rerank_id = None

    modes = [m for m in search_lib.MODES if m != "hybrid_rerank" or rerank_id]
    totals = {m: {"rel": 0, "decoy": 0} for m in modes}

    header = f"{'job':4} {'mode':15} {'relevant@'+str(args.k):12} {'decoys@'+str(args.k):10} first relevant rank"
    print(header)
    print("-" * len(header))
    for job in jobs:
        filters = search_lib.build_filters(**job["filters"])
        relevant, decoys = set(job["relevant_ids"]), set(job["decoy_ids"])
        for mode in modes:
            res = search_lib.run_search(
                es, mode, job["description"], filters, size=args.k, rerank_id=rerank_id
            )
            s = score_run(res["hits"], relevant, decoys)
            totals[mode]["rel"] += s["rel"]
            totals[mode]["decoy"] += s["decoy"]
            print(f"{job['id']:4} {mode:15} {s['rel']}/3{'':9} {s['decoy']}/3{'':7} {s['first_rel'] or '-'}")
        print()

    print("TOTAL across jobs (max 15 relevant, 15 decoys):")
    for mode in modes:
        print(f"  {mode:15} relevant {totals[mode]['rel']:2d}/15   decoys {totals[mode]['decoy']:2d}/15")


if __name__ == "__main__":
    main()
