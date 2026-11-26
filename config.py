"""Shared configuration and Elasticsearch client for the CV-matching demo."""
from __future__ import annotations

import os

from dotenv import load_dotenv
from elasticsearch import Elasticsearch

load_dotenv()

INDEX_NAME = os.getenv("INDEX_NAME", "cv-demo").strip() or "cv-demo"
ELASTIC_URL = os.getenv("ELASTIC_URL", "").strip()
ELASTIC_API_KEY = os.getenv("ELASTIC_API_KEY", "").strip()
EMBED_INFERENCE_ID = os.getenv("EMBED_INFERENCE_ID", "").strip()
RERANK_INFERENCE_ID = os.getenv("RERANK_INFERENCE_ID", "").strip()


class ConfigError(RuntimeError):
    """Raised when the demo is not configured correctly."""


def get_client() -> Elasticsearch:
    """Create an Elasticsearch client from the .env settings."""
    if not ELASTIC_URL or not ELASTIC_API_KEY:
        raise ConfigError(
            "ELASTIC_URL and ELASTIC_API_KEY are not set. "
            "Copy .env.example to .env and fill them in (README step 6)."
        )
    return Elasticsearch(ELASTIC_URL, api_key=ELASTIC_API_KEY, request_timeout=60)


def list_inference_endpoints(es: Elasticsearch) -> list[dict]:
    """Return every inference endpoint in the project as simple dicts."""
    resp = es.inference.get(inference_id="_all")
    body = resp.body if hasattr(resp, "body") else resp
    return [
        {
            "id": e.get("inference_id"),
            "task_type": e.get("task_type"),
            "service": e.get("service"),
        }
        for e in body.get("endpoints", [])
    ]


def resolve_rerank_id(es: Elasticsearch) -> str:
    """Use RERANK_INFERENCE_ID if set, else pick a rerank endpoint (Jina preferred)."""
    if RERANK_INFERENCE_ID:
        return RERANK_INFERENCE_ID
    rerankers = [e for e in list_inference_endpoints(es) if e["task_type"] == "rerank"]
    if not rerankers:
        raise ConfigError(
            "No rerank inference endpoint found in this project. Run "
            "'python list_endpoints.py' and, if none is listed, see README troubleshooting."
        )
    preferred = [e for e in rerankers if "jina" in (e["id"] or "").lower()]
    return (preferred or rerankers)[0]["id"]
