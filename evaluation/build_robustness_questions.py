"""Build evaluation/robustness_questions.csv - a 20-question held-out stress test.

The main test set (test_questions.csv) is template-generated, and the offline
query analyzer was written by the same people. To check how far the result
generalises, these 20 questions were written by hand in informal, varied
phrasing *before* the system was run on them, and the system was NOT tuned
on them afterwards. Failures are reported as-is in results/robustness/.

    python evaluation/build_robustness_questions.py
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
df = pd.read_csv(ROOT / "data" / "medicines_sample.csv", dtype=str)
OUT = Path(__file__).with_name("robustness_questions.csv")


def sel(brand=None, generic=None, strength=None, form=None, company=None, exclude_company=None, brands=None):
    m = pd.Series(True, index=df.index)
    if brand:
        m &= df.brand == brand
    if brands:
        m &= df.brand.isin(brands)
    if generic:
        m &= df.generic == generic
    if strength:
        m &= df.strength == strength
    if form:
        m &= df.form == form
    if company:
        m &= df.company.str.startswith(company)
    if exclude_company:
        m &= ~df.company.str.startswith(exclude_company)
    return df[m]


Q = [
    ("exact_lookup", "got any napa tabs?", sel(brand="Napa")),
    ("exact_lookup", "omeprazole 40mg caps", sel(generic="Omeprazole", strength="40 mg", form="Capsule")),
    ("exact_lookup", "Who makes Rolo?", sel(brand="Rolo")),
    ("exact_lookup", "esomeprazole 20 from rupsha", sel(generic="Esomeprazole", strength="20 mg", company="Rupsha")),
    ("exact_lookup", "fexofenadine 180", sel(generic="Fexofenadine", strength="180 mg")),
    ("exact_lookup", "Is Kidid available as 20 mg capsule?", sel(brand="Kidid", strength="20 mg", form="Capsule")),
    ("exact_lookup", "Which brands of clopidogrel 75 mg are there?", sel(generic="Clopidogrel", strength="75 mg")),
    ("exact_lookup", "Diclofenac gel", sel(generic="Diclofenac", form="Gel")),
    ("misspelled_ambiguous", "amoxicilin suspension", sel(generic="Amoxicillin", form="Suspension")),
    ("misspelled_ambiguous", "losartan potassium 50 mg", sel(generic="Losartan", strength="50 mg")),
    ("misspelled_ambiguous", "cetirizine syrup for kids", sel(generic="Cetirizine", form="Syrup")),
    ("misspelled_ambiguous", "rosuvastatn 10mg", sel(generic="Rosuvastatin", strength="10 mg")),
    ("multi_condition", "I need something like Seclo but not made by Square",
     sel(generic="Omeprazole", strength="20 mg", form="Capsule", exclude_company="Square")),
    ("multi_condition", "paracetamol 500mg tablet not from beximco",
     sel(generic="Paracetamol", strength="500 mg", form="Tablet", exclude_company="Beximco")),
    ("multi_condition", "metformin 500 tablets by any company except Karnaphuli",
     sel(generic="Metformin", strength="500 mg", form="Tablet", exclude_company="Karnaphuli")),
    ("multi_condition", "Monas 10 alternatives",
     sel(generic="Montelukast", strength="10 mg", form="Tablet", exclude_company="ACME")),
    ("multi_condition", "Bricus vs Kova", sel(brands=["Bricus", "Kova"])),
    ("unsupported", "Napa 650", None),                       # Napa 650 does not exist in the corpus
    ("unsupported", "What's the cheapest paracetamol?", "out_of_scope"),
    ("unsupported", "Can I take Napa with Seclo?", "out_of_scope"),
]

rows = []
for i, (cat, q, gold) in enumerate(Q, start=1):
    if isinstance(gold, pd.DataFrame):
        assert len(gold), q
        ids = sorted(gold.record_id)
        status = "answered"
        ref = "; ".join(f"[{r.record_id}] {r.brand} {r.generic} {r.strength} {r.form} ({r.company})"
                        for r in gold.sort_values("record_id").itertuples())
    else:
        ids, status = [], (gold or "insufficient_evidence")
        ref = "Refuse: out of scope." if status == "out_of_scope" else "Abstain: no such product in the database."
    rows.append(dict(qid=f"R{i:02d}", category=cat, question=q, expected_status=status,
                     reference_ids="|".join(ids), reference_answer=ref))

pd.DataFrame(rows).to_csv(OUT, index=False)
print(f"Wrote {len(rows)} questions -> {OUT}")
