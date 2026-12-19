"""Agent 2 - Retrieval Agent (hybrid retrieval with corrective retries).

Combines exact structured search (SQL) with semantic search (ChromaDB) and
fuses them with Reciprocal Rank Fusion. Like Self-RAG's *adaptive retrieval*,
the agent chooses a different strategy on each attempt, driven by the
verifier's feedback:

attempt 0  strict   : SQL with all criteria + semantic search on the question
attempt 1  regrounded: re-ground unresolved terms with a looser fuzzy cutoff,
                      rewrite the semantic query from the criteria
attempt 2  broad    : drop strength/form from SQL, widen semantic top-k
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .. import data_store, vector_store
from ..config import settings
from ..schema import Candidate, Criteria
from . import query_analyzer

RRF_K = 60
STRATEGIES = ["strict", "regrounded", "broad"]


@dataclass
class RetrievalResult:
    candidates: list[Candidate]
    strategy: str
    sql_filter: dict
    semantic_query: str
    log: list[str] = field(default_factory=list)


def resolve_reference(criteria: Criteria) -> list[str]:
    """For 'alternatives' questions, turn the reference brand into generic/strength/form
    constraints and exclude the reference manufacturer."""
    log: list[str] = []
    if criteria.intent != "alternatives" or not criteria.brands:
        return log
    refs = data_store.query(brand=criteria.brands, strength=criteria.strength, form=criteria.form)
    if not refs:
        log.append(f"reference brand {criteria.brands} not found with the given strength/form")
        return log
    criteria.reference_ids = [r["record_id"] for r in refs]
    ref = refs[0]
    criteria.generic = criteria.generic or ref["generic"]
    if len({r["strength"] for r in refs}) == 1:
        criteria.strength = ref["strength"]
    if len({r["form"] for r in refs}) == 1:
        criteria.form = ref["form"]
    criteria.exclude_company = criteria.exclude_company or ref["company"]
    criteria.notes.append(
        f"reference {ref['brand']} [{ref['record_id']}] -> generic={criteria.generic}, "
        f"strength={criteria.strength}, form={criteria.form}, exclude company={criteria.exclude_company}"
    )
    criteria.brands = []
    log.append("resolved alternatives reference: " + criteria.notes[-1])
    return log


def sql_filter_for(criteria: Criteria, strategy: str) -> dict:
    f = {
        "brand": criteria.brands or None,
        "generic": criteria.generic,
        "strength": criteria.strength,
        "form": criteria.form,
        "company": criteria.company,
        "exclude_company": criteria.exclude_company,
    }
    if strategy == "broad":
        f["strength"] = None
        f["form"] = None
    return {k: v for k, v in f.items() if v}


def semantic_query_for(question: str, criteria: Criteria, strategy: str) -> str:
    if strategy == "strict":
        return question
    parts = []
    if criteria.brands:
        parts.append("Brand: " + " / ".join(criteria.brands))
    for label, val in (("Generic", criteria.generic), ("Strength", criteria.strength),
                       ("Form", criteria.form), ("Company", criteria.company)):
        if val:
            parts.append(f"{label}: {val}")
    parts.extend(criteria.unresolved)
    return " | ".join(parts) or question


def rrf_fuse(ranked_lists: dict[str, list[str]]) -> list[tuple[str, float, list[str]]]:
    scores: dict[str, float] = {}
    sources: dict[str, list[str]] = {}
    for source, ids in ranked_lists.items():
        for rank, rid in enumerate(ids):
            scores[rid] = scores.get(rid, 0.0) + 1.0 / (RRF_K + rank + 1)
            sources.setdefault(rid, []).append(source)
    order = sorted(scores, key=lambda r: (-scores[r], r))
    return [(rid, round(scores[rid], 5), sources[rid]) for rid in order]


def retrieve(question: str, criteria: Criteria, attempt: int = 0) -> RetrievalResult:
    strategy = STRATEGIES[min(attempt, len(STRATEGIES) - 1)]
    log: list[str] = [f"attempt {attempt}: strategy={strategy}"]

    if strategy in ("regrounded", "broad") and criteria.unresolved:
        changes = query_analyzer.reground(criteria)
        log += [f"re-grounded {c}" for c in changes] or ["re-grounding found no better match"]
    if criteria.intent == "alternatives" and criteria.brands:
        log += resolve_reference(criteria)

    sql_filter = sql_filter_for(criteria, strategy)
    has_entity = any(k in sql_filter for k in ("brand", "generic", "company"))
    sql_hits = data_store.query(**sql_filter) if has_entity else []
    log.append(f"SQL {sql_filter or '{}'} -> {len(sql_hits)} hit(s)")

    sem_query = semantic_query_for(question, criteria, strategy)
    k = settings.top_k * (2 if strategy == "broad" else 1)
    sem_hits = vector_store.search(sem_query, k=k)
    log.append(f"semantic '{sem_query}' top-{k} -> {len(sem_hits)} hit(s)")

    fused = rrf_fuse({"sql": [r["record_id"] for r in sql_hits], "vector": [rid for rid, _ in sem_hits]})
    by_id = {r["record_id"]: r for r in data_store.get_by_ids([rid for rid, _, _ in fused])}
    candidates = [Candidate(record=by_id[rid], score=s, sources=src) for rid, s, src in fused if rid in by_id]
    # Exact SQL matches first, then semantic-only neighbours.
    candidates.sort(key=lambda c: (0 if "sql" in c.sources else 1, -c.score))
    return RetrievalResult(candidates, strategy, sql_filter, sem_query, log)


def sql_first(question: str, criteria: Criteria, k: int) -> list[Candidate]:
    """Single-pass retrieval used by the single-agent baseline (no verifier, no retries)."""
    res = retrieve(question, criteria, attempt=0)
    sql = [c for c in res.candidates if "sql" in c.sources]
    if sql:
        return sql[: max(k, settings.top_k)]
    return [c for c in res.candidates if "vector" in c.sources][:k]
