"""Baselines from the proposal.

1. ``vector_rag``          - conventional RAG: embed question -> top-k ChromaDB -> generate.
2. ``single_agent_hybrid`` - one agent: parse criteria -> SQL-first hybrid retrieval -> generate.
                             No evidence verifier and no corrective retries.
"""
from __future__ import annotations

import time

from . import llm, vector_store
from .agents import answer_generator, query_analyzer, retrieval_agent
from .config import settings
from .data_store import get_by_ids, record_text
from .schema import Candidate


def _result(system: str, question: str, answer: str, evidence: list[dict], t0: float, status: str, criteria=None) -> dict:
    usage = llm.usage()
    cited = [rid for rid, _ in answer_generator_ids(answer)]
    return {
        "system": system,
        "question": question,
        "answer": answer,
        "answer_ids": list(dict.fromkeys(cited)),
        "status": status,
        "evidence_ids": [r["record_id"] for r in evidence],
        "criteria": criteria.to_dict() if criteria else {},
        "retries": 0,
        "latency_s": round(time.perf_counter() - t0, 4),
        "llm_calls": usage.calls,
        "tokens": usage.total,
        "context_tokens_est": sum(llm.estimate_tokens(record_text(r)) for r in evidence),
        "trace": [],
    }


def answer_generator_ids(answer: str):
    from .agents.evidence_verifier import CITATION_RE

    return CITATION_RE.findall(answer)


def vector_rag(question: str) -> dict:
    llm.reset_usage()
    t0 = time.perf_counter()
    hits = vector_store.search(question, k=settings.baseline_k)
    by_id = {r["record_id"]: r for r in get_by_ids([h for h, _ in hits])}
    cands = [Candidate(by_id[h], s, ["vector"]) for h, s in hits if h in by_id]
    answer = answer_generator.generate(question, None, cands, settings.baseline_k)
    status = "answered" if answer_generator_ids(answer) else "insufficient_evidence"
    return _result("vector_rag", question, answer, [c.record for c in cands], t0, status)


def single_agent_hybrid(question: str) -> dict:
    llm.reset_usage()
    t0 = time.perf_counter()
    criteria = query_analyzer.analyze(question)
    if criteria.intent == "out_of_scope":
        answer = answer_generator.out_of_scope(criteria.out_of_scope_reason or "unsupported question")
        return _result("single_agent_hybrid", question, answer, [], t0, "out_of_scope", criteria)
    cands = retrieval_agent.sql_first(question, criteria, settings.baseline_k)
    answer = answer_generator.generate(question, criteria, cands, len(cands))
    status = "answered" if answer_generator_ids(answer) else "insufficient_evidence"
    return _result("single_agent_hybrid", question, answer, [c.record for c in cands], t0, status, criteria)
