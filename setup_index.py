"""Create the CV index. Run once (use --recreate to start over)."""
from __future__ import annotations

import argparse
import json

import config


def build_mappings(embed_inference_id: str = "") -> dict:
    semantic = {"type": "semantic_text"}
    if embed_inference_id:
        semantic["inference_id"] = embed_inference_id
    return {
        "properties": {
            "candidate_id": {"type": "keyword"},
            "name": {"type": "keyword"},
            "title": {"type": "text"},
            "location": {"type": "keyword"},
            "seniority": {"type": "keyword"},
            "sector": {"type": "keyword"},
            "years_experience": {"type": "integer"},
            "skills": {"type": "keyword"},
            # Lexical (BM25) field. copy_to also feeds the text into the semantic_text field.
            "cv_text": {"type": "text", "copy_to": "cv_semantic"},
            # Elasticsearch calls the embedding model at index time and chunks long text for us.
            "cv_semantic": semantic,
        }
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--recreate", action="store_true", help="delete the index first if it exists")
    args = parser.parse_args()

    es = config.get_client()
    index = config.INDEX_NAME
    mappings = build_mappings(config.EMBED_INFERENCE_ID)

    exists = es.indices.exists(index=index)
    if exists and args.recreate:
        es.indices.delete(index=index)
        print(f"Deleted existing index '{index}'.")
        exists = False
    if exists:
        print(f"Index '{index}' already exists. Use --recreate to delete and rebuild it.")
        return

    es.indices.create(index=index, mappings=mappings)
    print(f"Created index '{index}' with mappings:")
    print(json.dumps(mappings, indent=2))
    print(
        "Embedding endpoint:",
        config.EMBED_INFERENCE_ID or "(project default for semantic_text)",
    )


if __name__ == "__main__":
    main()
