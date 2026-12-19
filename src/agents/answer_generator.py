"""Agent 3 - Answer Generator.

Writes a draft answer that cites the record ID of every product it mentions.
Every answer line uses the fixed format

    - [MED-0001] Napa | Paracetamol 500 mg Tablet | Beximco Pharmaceuticals

so the Evidence Verifier can check each claim against the database.
"""
from __future__ import annotations

from .. import llm
from ..data_store import record_text
from ..schema import Candidate, Criteria

DISCLAIMER = "Source: product database records only. This is not clinical or substitution advice."


def format_line(rec: dict) -> str:
    return f"- [{rec['record_id']}] {rec['brand']} | {rec['generic']} {rec['strength']} {rec['form']} | {rec['company']}"


def render(records: list[dict], header: str | None = None) -> str:
    if not records:
        return insufficient("no record satisfied the request")
    head = header or f"Found {len(records)} matching record(s):"
    return "\n".join([head, *[format_line(r) for r in records], "", DISCLAIMER])


def insufficient(reason: str) -> str:
    return f"Insufficient evidence: {reason}. No answer is given rather than a guess."


def out_of_scope(reason: str) -> str:
    return (
        f"Out of scope: {reason}. The database only contains brand, generic name, strength, "
        "dosage form and manufacturer. Please consult a pharmacist or physician."
    )


LLM_SYSTEM = f"""You are the Answer Generator agent of a medicine product search system.
Answer ONLY from the evidence records given. For every product you mention output one line exactly as:
- [RECORD_ID] Brand | Generic Strength Form | Company
Start with one short sentence, list the matching records, and end with: "{DISCLAIMER}"
Do not include evidence records that do not satisfy the user's criteria. Never invent records,
never give dosage, side-effect, price or clinical substitution advice. If no evidence record
satisfies the question, reply exactly: "Insufficient evidence: no record satisfied the request."."""


def generate(question: str, criteria: Criteria | None, candidates: list[Candidate], limit: int) -> str:
    """Draft an answer from the top ``limit`` candidates."""
    evidence = [c.record for c in candidates[:limit]]
    if not evidence:
        return insufficient("retrieval returned no records")
    if not llm.enabled():
        # Offline: the draft lists the retrieved evidence; judging relevance is
        # left to the Evidence Verifier (or to nobody, in the baselines).
        return render(evidence)
    crit = criteria.to_dict() if criteria else {}
    user = (
        f"Question: {question}\nParsed criteria: {crit}\n\nEvidence records:\n"
        + "\n".join(f"[{r['record_id']}] {record_text(r)}" for r in evidence)
    )
    return llm.chat("answer_generator", LLM_SYSTEM, user, max_tokens=700)
