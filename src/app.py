"""Streamlit demo UI.

    streamlit run src/app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from src import baselines, pipeline  # noqa: E402
from src.config import settings  # noqa: E402
from src.data_store import get_by_ids  # noqa: E402

SYSTEMS = {
    "Multi-agent hybrid RAG (proposed)": pipeline.run,
    "Single-agent hybrid RAG (baseline)": baselines.single_agent_hybrid,
    "Conventional vector RAG (baseline)": baselines.vector_rag,
}
EXAMPLES = [
    "Find products matching Napa 500, but from another company.",
    "napaa 500",
    "Which companies other than Square make Fexofenadine 120 mg tablets?",
    "montelucast 5 mg chewable tablets",
    "What are the side effects of Seclo 20 mg?",
    "Show Zolpidem 10 mg tablets.",
]

st.set_page_config(page_title="Medicine Search - Multi-Agent Hybrid RAG", layout="wide")
st.title("Multi-Agent Hybrid RAG for Medicine Search")
st.caption(f"LLM provider: **{settings.llm_provider}** · Sample corpus · Not clinical advice")

with st.sidebar:
    system_name = st.radio("System", list(SYSTEMS))
    example = st.selectbox("Example questions", ["(type your own)", *EXAMPLES])

question = st.text_input("Ask about a medicine", value="" if example.startswith("(") else example)
if st.button("Search", type="primary") and question.strip():
    with st.spinner("Agents working..."):
        res = SYSTEMS[system_name](question.strip())
    status_color = {"answered": "green", "out_of_scope": "orange", "insufficient_evidence": "red"}[res["status"]]
    st.markdown(f"**Status:** :{status_color}[{res['status']}]  ·  retries: {res['retries']}  ·  "
                f"latency: {res['latency_s'] * 1000:.0f} ms  ·  LLM tokens: {res['tokens']}")
    st.text(res["answer"])

    if res["answer_ids"]:
        st.subheader("Verified evidence records")
        st.dataframe(pd.DataFrame(get_by_ids(res["answer_ids"])), hide_index=True, width="stretch")

    if res["trace"]:
        st.subheader("Agent trace")
        for step in res["trace"]:
            with st.expander(step["agent"] + (f" (attempt {step['attempt']})" if "attempt" in step else "")):
                st.json({k: v for k, v in step.items() if k != "agent"})
