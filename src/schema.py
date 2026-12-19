"""Shared data structures passed between agents."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Criteria:
    """Search criteria produced by the Query Analyzer (Agent 1)."""

    intent: str = "lookup"                 # lookup | alternatives | compare | out_of_scope
    brands: list[str] = field(default_factory=list)
    generic: str | None = None
    strength: str | None = None
    form: str | None = None
    company: str | None = None
    exclude_company: str | None = None
    unresolved: list[str] = field(default_factory=list)   # terms that could not be grounded
    out_of_scope_reason: str | None = None
    reference_ids: list[str] = field(default_factory=list)  # records of the brand in an "alternatives" query
    notes: list[str] = field(default_factory=list)

    def has_constraints(self) -> bool:
        return bool(self.brands or self.generic or self.company or self.unresolved)

    def to_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v not in (None, [], "")}


@dataclass
class Candidate:
    record: dict
    score: float
    sources: list[str]                      # "sql" and/or "vector"


@dataclass
class Verdict:
    """Output of the Evidence Verifier (Agent 4) - our explicit stand-in for
    Self-RAG's ISREL / ISSUP / ISUSE reflection tokens."""

    decision: str                           # accept | retry | abstain
    accepted_ids: list[str] = field(default_factory=list)
    rejected: dict[str, str] = field(default_factory=dict)  # record_id -> reason (ISREL = irrelevant)
    unsupported_citations: list[str] = field(default_factory=list)  # ISSUP failures in the draft
    feedback: str = ""
