"""Print the inference endpoints (embedding and rerank models) available in your project."""
from __future__ import annotations

import config


def main() -> None:
    es = config.get_client()
    endpoints = config.list_inference_endpoints(es)
    if not endpoints:
        print("No inference endpoints returned.")
        return
    print(f"{'inference_id':45} {'task_type':18} service")
    print("-" * 80)
    for e in sorted(endpoints, key=lambda e: (e["task_type"] or "", e["id"] or "")):
        print(f"{e['id']:45} {e['task_type']:18} {e['service']}")
    print()
    print("Use a 'text_embedding' or 'sparse_embedding' id for EMBED_INFERENCE_ID (optional),")
    print("and a 'rerank' id for RERANK_INFERENCE_ID (optional) in your .env file.")


if __name__ == "__main__":
    main()
