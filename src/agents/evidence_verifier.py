"""Agent 4 - Evidence Verifier.

Self-RAG trains a model to emit reflection tokens. We replace them with
explicit, auditable checks:

* ISREL  (is the record relevant?)  -> field-by-field check of every retrieved
  record against the criteria (generic, strength, form, company, brand,
  excluded manufacturer, unresolved terms).
* ISSUP  (is the answer supported?)  -> every record ID cited in the draft must
  exist in the evidence and the brand/strength written next to it must match
  the database record.
* ISUSE  (is the answer useful?)     -> at least one verified record.
  Otherwise ask the Retrieval Agent to retry (max. 2 retries) or abstain.
"""
from __future__ import annotations

import re

from rapidfuzz import fuzz

from ..data_store import norm, strength_matches
from ..schema import Candidate, Criteria, Verdict

CITATION_RE = re.compile(r"\[(MED-\d+)\]([^\n]*)")
TERM_MATCH = 70


def check_record(rec: dict, c: Criteria) -> str | None:
    """Return None if the record satisfies the criteria, else the reason it does not."""
    if c.brands and norm(rec["brand"]) not in {norm(b) for b in c.brands}:
        return f"brand {rec['brand']} not in {c.brands}"
    if c.generic and norm(rec["generic"]) != norm(c.generic):
        return f"generic {rec['generic']} != {c.generic}"
    if c.strength and not strength_matches(rec["strength"], c.strength):
        return f"strength {rec['strength']} != {c.strength}"
    if c.form and norm(rec["form"]) != norm(c.form):
        return f"form {rec['form']} != {c.form}"
    if c.company and norm(rec["company"]) != norm(c.company):
        return f"company {rec['company']} != {c.company}"
    if c.exclude_company and norm(rec["company"]) == norm(c.exclude_company):
        return f"company {rec['company']} is the excluded manufacturer"
    if c.intent == "alternatives" and rec["record_id"] in c.reference_ids:
        return "record is the reference product itself"
    for term in c.unresolved:
        best = max(fuzz.ratio(term, rec["brand"].lower()), fuzz.ratio(term, rec["generic"].lower()))
        if best < TERM_MATCH:
            return f"unrecognised term '{term}' does not match this record"
    return None


def check_citations(draft: str, evidence: dict[str, dict]) -> tuple[list[str], list[str]]:
    """Return (supported_ids, unsupported_ids) for the IDs cited in the draft."""
    supported, unsupported = [], []
    for rid, line in CITATION_RE.findall(draft):
        rec = evidence.get(rid)
        ok = (
            rec is not None
            and norm(rec["brand"]) in norm(line)
            and norm(rec["strength"]) in norm(line)
        )
        (supported if ok else unsupported).append(rid)
    return supported, unsupported


def verify(criteria: Criteria, candidates: list[Candidate], draft: str, attempt: int, max_retries: int) -> Verdict:
    if not criteria.has_constraints():
        reason = "the question names no medicine, generic or company that exists in the database"
        decision = "retry" if attempt < max_retries else "abstain"
        return Verdict(decision=decision, feedback=reason)

    accepted, rejected = [], {}
    for cand in candidates:
        why = check_record(cand.record, criteria)
        if why is None:
            accepted.append(cand.record["record_id"])
        else:
            rejected[cand.record["record_id"]] = why

    evidence = {c.record["record_id"]: c.record for c in candidates}
    _, unsupported = check_citations(draft, evidence)

    if accepted:
        return Verdict("accept", accepted, rejected, unsupported,
                       feedback=f"{len(accepted)} record(s) verified, {len(rejected)} rejected")

    reasons = sorted({r.split(" != ")[0].split(" ")[0] for r in rejected.values()})
    feedback = (
        f"no retrieved record satisfies the criteria (mismatched fields: {', '.join(reasons) or 'n/a'}; "
        f"unresolved terms: {criteria.unresolved or 'none'})"
    )
    decision = "retry" if attempt < max_retries else "abstain"
    return Verdict(decision, [], rejected, unsupported, feedback)
