"""Agent 1 - Query Analyzer.

Turns a natural-language question into structured :class:`Criteria`.

* LLM mode: the LLM proposes the criteria as JSON (separate agent prompt).
* Offline mode: a deterministic rule-based parser.

In both modes every proposed value is *grounded* against the database
vocabulary with fuzzy matching (rapidfuzz), which is what fixes misspelled
medicine names. Terms that cannot be grounded are kept in ``unresolved`` so the
verifier can refuse to answer instead of guessing.
"""
from __future__ import annotations

import re

from rapidfuzz import fuzz, process

from .. import llm
from ..data_store import vocabulary
from ..schema import Criteria

STRICT_CUTOFF = 85      # first attempt
RELAXED_CUTOFF = 70     # corrective retrieval (retry)

OUT_OF_SCOPE_PATTERNS = {
    r"\bdos(e|es|age|ing)\b": "dosage information is not in the database",
    r"\bside[\s-]?effects?\b|\badverse\b": "side-effect information is not in the database",
    r"\binteract(ion|ions|s)?\b": "drug-interaction information is not in the database",
    r"\bpregnan(t|cy)\b|\bbreast[\s-]?feeding\b": "clinical safety information is not in the database",
    r"\b(price|cost|cheap(er|est)?|expensive)\b": "price information is not in the database",
    r"\b(better|best|recommend\w*|should i|safe|treat\w*|cure)\b": "the system does not give clinical recommendations",
}

ALTERNATIVE_PATTERNS = r"\b(another|other|different|alternative|alternatives|substitute|except|excluding|besides|instead)\b"
EXCLUDE_TRIGGERS = {"than", "except", "excluding", "besides", "not", "without"}
COMPARE_PATTERNS = r"\b(compare|comparison|versus|vs|difference)\b"

FORM_SYNONYMS = {
    "chewable": "Chewable Tablet",
    "tablet": "Tablet", "tablets": "Tablet", "tab": "Tablet", "tabs": "Tablet",
    "capsule": "Capsule", "capsules": "Capsule", "cap": "Capsule", "caps": "Capsule",
    "syrup": "Syrup", "syrups": "Syrup",
    "suspension": "Suspension", "susp": "Suspension",
    "inhaler": "Inhaler", "inhalers": "Inhaler",
    "gel": "Gel",
    "suppository": "Suppository", "suppositories": "Suppository",
}

STOPWORDS = set("""
a about all also an and any are as available be brand brands but by can could company companies compare comparison
details difference different do does drug drugs each every exact exist exists find for form forms from generic
generics get give have i in info information is it its list listed make makes made manufacture manufactured
manufacturer manufacturers manufactures match matches matching me medicine medicines more name named names of on
one or other others product products produce produces same see show similar so strength strengths such tell than
that the their them there these this those to under versus vs want what which who with without you your another
alternative alternatives substitute except excluding besides instead not please both between and record records
search look looking need option options version versions kind type types sold sell sells contain
contains containing ingredient ingredients active mg mcg ml g percent
""".split())

UNIT_RE = r"(mg|mcg|g|ml|%)"
STRENGTH_RE = re.compile(rf"(\d+(?:\.\d+)?)\s*{UNIT_RE}?(?:\s*/\s*(\d+)\s*ml)?", re.I)


def _company_aliases() -> dict[str, str]:
    """'beximco' -> 'Beximco Pharmaceuticals' (first word of each company)."""
    return {c.split()[0].lower(): c for c in vocabulary()["company"]}


def ground(term: str, cutoff: int) -> tuple[str, str, float] | None:
    """Best (field, value, score) for a term across brand / generic / company."""
    term = term.lower()
    best = None
    choices = {
        "brand": {b.lower(): b for b in vocabulary()["brand"]},
        "generic": {g.lower(): g for g in vocabulary()["generic"]},
        "company": _company_aliases(),
    }
    for field, mapping in choices.items():
        if term in mapping:  # exact hit wins immediately
            return field, mapping[term], 100.0
        if len(term) <= 3:   # short tokens: exact only (avoid 'tab' -> 'Taba')
            continue
        hit = process.extractOne(term, list(mapping), scorer=fuzz.ratio, score_cutoff=cutoff)
        if hit and (best is None or hit[1] > best[2]):
            best = (field, mapping[hit[0]], float(hit[1]))
    return best


def _extract_strength(question: str) -> str | None:
    m = STRENGTH_RE.search(question)
    if not m:
        return None
    num, unit, per_ml = m.group(1), (m.group(2) or "").lower(), m.group(3)
    if unit == "%":
        return f"{num}%"
    s = f"{num} {unit}".strip()
    if per_ml:
        s += f"/{per_ml} ml"
    return s


def _detect_out_of_scope(q: str) -> str | None:
    for pattern, reason in OUT_OF_SCOPE_PATTERNS.items():
        if re.search(pattern, q):
            return reason
    return None


def analyze_rules(question: str, cutoff: int = STRICT_CUTOFF) -> Criteria:
    q = question.lower()
    c = Criteria()
    c.out_of_scope_reason = _detect_out_of_scope(q)
    if c.out_of_scope_reason:
        c.intent = "out_of_scope"
    elif re.search(COMPARE_PATTERNS, q):
        c.intent = "compare"
    elif re.search(ALTERNATIVE_PATTERNS, q):
        c.intent = "alternatives"

    c.strength = _extract_strength(q)
    words = re.findall(r"[a-z][a-z\-]*", q)
    # forms ("chewable tablet" must win over "tablet")
    for w in words:
        if w in FORM_SYNONYMS:
            c.form = FORM_SYNONYMS[w]
            if w == "chewable":
                break

    for i, w in enumerate(words):
        if w in STOPWORDS or w in FORM_SYNONYMS or len(w) < 3:
            continue
        hit = ground(w, cutoff)
        if hit is None:
            c.unresolved.append(w)
            continue
        field, value, score = hit
        if score < 100:
            c.notes.append(f"'{w}' grounded to {field} '{value}' (similarity {score:.0f})")
        if field == "brand" and value not in c.brands:
            c.brands.append(value)
        elif field == "generic":
            c.generic = value
        elif field == "company":
            if EXCLUDE_TRIGGERS & set(words[max(0, i - 3):i]):
                c.exclude_company = value
                if c.intent == "lookup":
                    c.intent = "alternatives"
            else:
                c.company = value
    return c


LLM_SYSTEM = """You are the Query Analyzer agent of a medicine product search system.
Extract search criteria from the user's question. Reply with ONE JSON object only:
{"intent": "lookup|alternatives|compare|out_of_scope",
 "brands": [brand names mentioned], "generic": str|null, "strength": str|null (e.g. "500 mg"),
 "form": str|null (Tablet, Capsule, Syrup, Suspension, Inhaler, Gel, Suppository, Chewable Tablet),
 "company": str|null, "exclude_company": str|null, "out_of_scope_reason": str|null}
Rules: "alternatives" = same generic/strength/form from another company. The database only has
brand, generic, strength, form and company - questions about dosage, side effects, interactions,
price or clinical advice are "out_of_scope". Keep misspelled names as written; they are corrected later."""


def analyze_llm(question: str, cutoff: int = STRICT_CUTOFF) -> Criteria:
    data = llm.parse_json(llm.chat("query_analyzer", LLM_SYSTEM, question, max_tokens=300))
    rule = analyze_rules(question, cutoff)  # safety net for scope + strength parsing
    if not data:
        rule.notes.append("LLM analyzer returned no JSON; used rule-based parse")
        return rule
    c = Criteria(intent=data.get("intent") or rule.intent)
    c.out_of_scope_reason = data.get("out_of_scope_reason") or rule.out_of_scope_reason
    if rule.intent == "out_of_scope":
        c.intent = "out_of_scope"
    c.strength = data.get("strength") or rule.strength
    form = (data.get("form") or "").lower().split()
    c.form = FORM_SYNONYMS.get(form[0], None) if form else rule.form
    if form and form[0] == "chewable":
        c.form = "Chewable Tablet"
    for b in data.get("brands") or []:
        hit = ground(str(b), cutoff)
        if hit and hit[0] == "brand":
            c.brands.append(hit[1])
        else:
            c.unresolved.append(str(b).lower())
    for key in ("generic", "company", "exclude_company"):
        val = data.get(key)
        if not val:
            continue
        hit = ground(str(val).split()[0], cutoff)
        expected = "company" if "company" in key else "generic"
        if hit and hit[0] == expected:
            setattr(c, key, hit[1])
        else:
            c.unresolved.append(str(val).lower())
    return c


def analyze(question: str, cutoff: int = STRICT_CUTOFF) -> Criteria:
    return analyze_llm(question, cutoff) if llm.enabled() else analyze_rules(question, cutoff)


def reground(criteria: Criteria, cutoff: int = RELAXED_CUTOFF) -> list[str]:
    """Corrective step: retry grounding of unresolved terms with a looser cutoff."""
    changes, still = [], []
    for term in criteria.unresolved:
        hit = ground(term, cutoff)
        if hit is None:
            still.append(term)
            continue
        field, value, score = hit
        changes.append(f"'{term}' -> {field} '{value}' (similarity {score:.0f})")
        if field == "brand" and value not in criteria.brands:
            criteria.brands.append(value)
        elif field == "generic" and not criteria.generic:
            criteria.generic = value
        elif field == "company" and not criteria.company and not criteria.exclude_company:
            criteria.company = value
    criteria.unresolved = still
    return changes
