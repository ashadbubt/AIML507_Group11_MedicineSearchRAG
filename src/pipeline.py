"""Proposed system: four collaborating agents orchestrated with LangGraph.

    question -> [1 Query Analyzer] --out of scope--------------------------> final
                      |
                      v
               [2 Retrieval Agent] <--- retry (max 2) ---+
                      |                                  |
                      v                                  |
               [3 Answer Generator] -> [4 Evidence Verifier] -> final
"""
from __future__ import annotations

import time
from functools import lru_cache
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from . import llm
from .agents import answer_generator, evidence_verifier, query_analyzer, retrieval_agent
from .config import settings
from .data_store import record_text
from .schema import Candidate, Criteria, Verdict


class State(TypedDict, total=False):
    question: str
    criteria: Criteria
    attempt: int
    candidates: list[Candidate]
    draft: str
    verdict: Verdict
    answer: str
    answer_ids: list[str]
    status: str                 # answered | insufficient_evidence | out_of_scope
    evidence_ids: list[str]     # everything retrieved over all attempts
    context_tokens: int         # estimated evidence tokens handed to the generator
    trace: list[dict[str, Any]]


def _trace(state: State, agent: str, **info) -> list[dict]:
    return [*state.get("trace", []), {"agent": agent, **info}]


def analyze_node(state: State) -> State:
    c = query_analyzer.analyze(state["question"])
    return {"criteria": c, "attempt": 0, "evidence_ids": [],
            "trace": _trace(state, "1. Query Analyzer", criteria=c.to_dict())}


def retrieve_node(state: State) -> State:
    res = retrieval_agent.retrieve(state["question"], state["criteria"], state["attempt"])
    ids = [c.record["record_id"] for c in res.candidates]
    return {
        "candidates": res.candidates,
        "evidence_ids": list(dict.fromkeys([*state.get("evidence_ids", []), *ids])),
        "trace": _trace(state, "2. Retrieval Agent", attempt=state["attempt"], strategy=res.strategy,
                        log=res.log, candidates=[f"{c.record['record_id']} ({'+'.join(c.sources)})"
                                                 for c in res.candidates[:15]]),
    }


def generate_node(state: State) -> State:
    n_sql = sum(1 for c in state["candidates"] if "sql" in c.sources)
    limit = max(settings.top_k, n_sql)
    draft = answer_generator.generate(state["question"], state["criteria"], state["candidates"], limit)
    ctx = sum(llm.estimate_tokens(record_text(c.record)) for c in state["candidates"][:limit])
    return {"candidates": state["candidates"][:limit], "draft": draft,
            "context_tokens": state.get("context_tokens", 0) + ctx,
            "trace": _trace(state, "3. Answer Generator", draft=draft)}


def verify_node(state: State) -> State:
    v = evidence_verifier.verify(state["criteria"], state["candidates"], state["draft"],
                                 state["attempt"], settings.max_retries)
    update: State = {"verdict": v, "trace": _trace(
        state, "4. Evidence Verifier", decision=v.decision, accepted=v.accepted_ids,
        rejected=v.rejected, unsupported_citations=v.unsupported_citations, feedback=v.feedback)}
    if v.decision == "retry":
        update["attempt"] = state["attempt"] + 1
    return update


def finalize_node(state: State) -> State:
    c = state["criteria"]
    if c.intent == "out_of_scope":
        return {"answer": answer_generator.out_of_scope(c.out_of_scope_reason or "unsupported question"),
                "answer_ids": [], "status": "out_of_scope"}
    v = state["verdict"]
    if v.decision != "accept":
        return {"answer": answer_generator.insufficient(v.feedback), "answer_ids": [],
                "status": "insufficient_evidence"}
    accepted = set(v.accepted_ids)
    records = [cand.record for cand in state["candidates"] if cand.record["record_id"] in accepted]
    cited, unsupported = evidence_verifier.check_citations(state["draft"], {r["record_id"]: r for r in records})
    if llm.enabled() and not unsupported and set(cited) == accepted:
        answer = state["draft"]          # LLM draft fully verified: keep its wording
    else:
        answer = answer_generator.render(records)   # rebuild from verified records only
    return {"answer": answer, "answer_ids": [r["record_id"] for r in records], "status": "answered"}


def _route_after_analyze(state: State) -> str:
    return "finalize" if state["criteria"].intent == "out_of_scope" else "retrieve"


def _route_after_verify(state: State) -> str:
    return "retrieve" if state["verdict"].decision == "retry" else "finalize"


@lru_cache(maxsize=1)
def build_graph():
    g = StateGraph(State)
    g.add_node("analyze", analyze_node)
    g.add_node("retrieve", retrieve_node)
    g.add_node("generate", generate_node)
    g.add_node("verify", verify_node)
    g.add_node("finalize", finalize_node)
    g.set_entry_point("analyze")
    g.add_conditional_edges("analyze", _route_after_analyze, {"retrieve": "retrieve", "finalize": "finalize"})
    g.add_edge("retrieve", "generate")
    g.add_edge("generate", "verify")
    g.add_conditional_edges("verify", _route_after_verify, {"retrieve": "retrieve", "finalize": "finalize"})
    g.add_edge("finalize", END)
    return g.compile()


def run(question: str) -> dict:
    """Run the multi-agent pipeline and return a JSON-serialisable result."""
    usage = llm.reset_usage()
    t0 = time.perf_counter()
    out = build_graph().invoke({"question": question, "trace": []}, {"recursion_limit": 30})
    latency = time.perf_counter() - t0
    retries = sum(1 for t in out["trace"] if t["agent"].startswith("2.")) - 1
    return {
        "system": "multi_agent",
        "question": question,
        "answer": out["answer"],
        "answer_ids": out["answer_ids"],
        "status": out["status"],
        "evidence_ids": out.get("evidence_ids", []),
        "criteria": out["criteria"].to_dict(),
        "retries": max(retries, 0),
        "latency_s": round(latency, 4),
        "llm_calls": usage.calls,
        "tokens": usage.total,
        "context_tokens_est": out.get("context_tokens", 0),
        "trace": out["trace"],
    }
