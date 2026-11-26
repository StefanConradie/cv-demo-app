"""Streamlit demo: compare keyword, semantic, hybrid and hybrid + rerank search on synthetic CVs."""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

import config
import generate_data
import search_lib

st.set_page_config(page_title="CV matching with Elasticsearch", layout="wide")

JOBS_PATH = Path("data/jobs.json")
JOBS = json.loads(JOBS_PATH.read_text(encoding="utf-8")) if JOBS_PATH.exists() else []
JOBS_BY_TITLE = {f"{j['id']}: {j['title']}": j for j in JOBS}
CUSTOM = "Custom (type your own)"


@st.cache_resource(show_spinner=False)
def _client():
    return config.get_client()


@st.cache_resource(show_spinner=False)
def _rerank_id():
    return config.resolve_rerank_id(_client())


def _badge(hit_id: str, job: dict | None) -> str:
    if not job:
        return ""
    if hit_id in job.get("relevant_ids", []):
        return "✅ **planted match**"
    if hit_id in job.get("decoy_ids", []):
        return "⚠️ **keyword decoy**"
    return ""


def _render_column(mode: str, result: dict, job: dict | None, show_labels: bool) -> None:
    st.subheader(search_lib.MODE_LABELS[mode])
    caption = f"Elasticsearch took {result['took_ms']} ms · round trip {result['wall_ms']:.0f} ms"
    if show_labels and job:
        ids = [h["id"] for h in result["hits"]]
        rel = sum(1 for i in ids if i in job["relevant_ids"])
        dec = sum(1 for i in ids if i in job["decoy_ids"])
        caption += f" · ✅ {rel}/3 relevant · ⚠️ {dec}/3 decoys"
    st.caption(caption)
    for rank, hit in enumerate(result["hits"], start=1):
        with st.container(border=True):
            label = _badge(hit["id"], job) if show_labels else ""
            st.markdown(f"**{rank}. {hit['title']}** &nbsp; `{hit['id']}` {label}")
            st.caption(
                f"{hit['location']} · {hit['seniority']} · {hit['sector']} · "
                f"{hit['years_experience']} yrs · score {hit['score']:.3f}"
            )
            text = hit.get("cv_text") or ""
            st.write(text[:230] + ("…" if len(text) > 230 else ""))
    with st.expander("Show the query sent to Elasticsearch"):
        st.code(json.dumps({"retriever": result["retriever"]}, indent=2), language="json")


st.title("CV matching with Elasticsearch")
st.write(
    "Pick a job (or type your own), choose filters, and compare four ways of searching "
    "the synthetic CV index. All CVs are fake."
)

with st.sidebar:
    st.header("Job")
    choice = st.selectbox("Choose a job", [CUSTOM] + list(JOBS_BY_TITLE), key="job_choice")
    job = JOBS_BY_TITLE.get(choice)
    default_text = job["description"] if job else ""
    default_filters = job["filters"] if job else {}

    text = st.text_area(
        "Job description (the search text)",
        value=default_text,
        height=220,
        key=f"text_{choice}",
    )

    st.header("Filters (exact match)")
    location = st.multiselect(
        "Location", generate_data.LOCATIONS, default=default_filters.get("location", []), key=f"loc_{choice}"
    )
    seniority = st.multiselect(
        "Seniority", generate_data.SENIORITY, default=default_filters.get("seniority", []), key=f"sen_{choice}"
    )
    sector = st.multiselect(
        "Sector", generate_data.SECTORS, default=default_filters.get("sector", []), key=f"sec_{choice}"
    )
    min_years = st.number_input("Minimum years of experience", min_value=0, max_value=40, value=0, key=f"yrs_{choice}")

    st.header("Search settings")
    modes = st.multiselect(
        "Modes to compare",
        list(search_lib.MODES),
        default=list(search_lib.MODES),
        format_func=lambda m: search_lib.MODE_LABELS[m],
    )
    size = st.slider("Results to show", 3, 15, 8)
    window = st.slider("Fusion window (results each retriever contributes to RRF)", 20, 200, 100, step=10)
    rerank_window = st.slider("Rerank window (results sent to the reranker)", 10, 100, 50, step=10)
    show_labels = st.checkbox("Show demo labels (planted matches and decoys)", value=bool(job))

    run = st.button("Search", type="primary", key="run")

if run:
    if not text.strip():
        st.warning("Type or choose a job description first.")
    elif not modes:
        st.warning("Choose at least one mode to compare.")
    else:
        try:
            es = _client()
            filters = search_lib.build_filters(location, seniority, sector, min_years or None)
            results = {}
            with st.spinner("Searching…"):
                for mode in modes:
                    rid = _rerank_id() if mode == "hybrid_rerank" else None
                    results[mode] = search_lib.run_search(
                        es, mode, text, filters, size=size, window=window, rerank_window=rerank_window, rerank_id=rid
                    )
            cols = st.columns(len(modes))
            for col, mode in zip(cols, modes):
                with col:
                    _render_column(mode, results[mode], job, show_labels)
            st.caption(
                "Scores are not comparable between columns: BM25 scores, semantic scores, RRF scores "
                "and reranker scores use different scales."
            )
        except config.ConfigError as exc:
            st.error(str(exc))
        except Exception as exc:  # noqa: BLE001 - show any Elasticsearch error in the UI
            st.error(f"Search failed: {exc}")
else:
    st.info("Choose a job in the sidebar and click **Search**.")
