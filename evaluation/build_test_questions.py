"""Build evaluation/test_questions.csv (50 questions with reference answers).

Mix (as in the proposal): 15 exact lookups, 15 misspelled / ambiguous,
15 multi-condition comparisons, 5 unsupported questions.

Reference answers are computed here with plain pandas filters over the CSV,
independently of the system's code (no fuzzy matching, no SQL, no embeddings).
The output CSV is committed; re-run only if you regenerate the data.

    python evaluation/build_test_questions.py
"""
from __future__ import annotations

import random
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "medicines_sample.csv"
OUT = Path(__file__).with_name("test_questions.csv")
rng = random.Random(2026)

df = pd.read_csv(DATA, dtype=str)
FORM_PLURAL = {"Tablet": "tablets", "Capsule": "capsules", "Syrup": "syrup", "Suspension": "suspension",
               "Inhaler": "inhalers", "Gel": "gel", "Suppository": "suppositories", "Chewable Tablet": "chewable tablets"}
GENERIC_TYPOS = {
    "Paracetamol": "paracitamol", "Omeprazole": "omeprazol", "Montelukast": "montelucast",
    "Fexofenadine": "fexofenadin", "Azithromycin": "azithromicin", "Esomeprazole": "esomeprazol",
    "Amlodipine": "amlodipin", "Metformin": "metformine", "Cetirizine": "cetrizine",
    "Ciprofloxacin": "ciprofloxacine",
}

rows: list[dict] = []


def num(strength: str) -> str:
    return strength.split()[0]


def short(company: str) -> str:
    return company.split()[0]


def add(category: str, question: str, gold: pd.DataFrame | None, status: str = "answered", note: str = "") -> None:
    ids = sorted(gold["record_id"]) if gold is not None else []
    if status == "answered":
        assert ids, f"empty gold for: {question}"
        ref = "; ".join(
            f"[{r.record_id}] {r.brand} {r.generic} {r.strength} {r.form} ({r.company})"
            for r in gold.sort_values("record_id").itertuples()
        )
    elif status == "out_of_scope":
        ref = f"Refuse: out of scope ({note})."
    else:
        ref = f"Abstain: insufficient evidence ({note})."
    rows.append(dict(qid=f"Q{len(rows) + 1:02d}", category=category, question=question,
                     expected_status=status, reference_ids="|".join(ids), reference_answer=ref))


def typo(word: str) -> str:
    """Deterministic single-edit misspelling of a brand name."""
    w = word.lower()
    if len(w) <= 4:
        return w + w[-1]                       # napa -> napaa
    op = rng.choice(["drop", "swap", "double"])
    i = rng.randrange(1, len(w) - 1)
    if op == "drop":
        return w[:i] + w[i + 1:]
    if op == "swap":
        return w[:i] + w[i + 1] + w[i] + w[i + 2:]
    return w[:i] + w[i] + w[i:]


by_brand = df.groupby("brand")
synthetic = df[~df["brand"].isin(["Napa", "Ace", "Seclo", "Fexo", "Monas"])]
multi_brands = sorted(b for b, g in synthetic.groupby("brand") if len(g) >= 2)
single_brands = sorted(set(synthetic["brand"]) - set(multi_brands))
rng.shuffle(multi_brands)
rng.shuffle(single_brands)


def brand_rows(b: str) -> pd.DataFrame:
    return df[df["brand"] == b]


# ---------------------------------------------------------------- 1. exact lookups (15)
C = "exact_lookup"
add(C, "What is the generic name of Napa?", brand_rows("Napa"))
add(C, "Which company makes Seclo?", brand_rows("Seclo"))
add(C, "Show Ace 500 mg tablet.", df[(df.brand == "Ace") & (df.strength == "500 mg")])
for b in multi_brands[:3]:
    r = brand_rows(b).iloc[0]
    add(C, f"Show {b} {r.strength}.", df[(df.brand == b) & (df.strength == r.strength)])
for b in single_brands[:3]:
    add(C, f"Which company manufactures {b}?", brand_rows(b))
combos = (df.groupby(["generic", "strength", "form"]).size().reset_index(name="n")
            .query("2 <= n <= 8").sample(frac=1, random_state=7))
for r in combos.head(3).itertuples():
    add(C, f"List all {r.generic} {r.strength} {FORM_PLURAL[r.form]}.",
        df[(df.generic == r.generic) & (df.strength == r.strength) & (df.form == r.form)])
gc = df[df.company.str.contains("Pharma|Labs|Healthcare|Sciences|Drugs|Biotech")] \
    .groupby(["generic", "company"]).size().reset_index(name="n").sample(frac=1, random_state=11)
for r in gc.head(3).itertuples():
    add(C, f"Which {r.generic} products does {short(r.company)} make?",
        df[(df.generic == r.generic) & (df.company == r.company)])

# ---------------------------------------------------------------- 2. misspelled / ambiguous (15)
C = "misspelled_ambiguous"
add(C, "napaa 500", df[(df.brand == "Napa") & (df.strength == "500 mg")])
add(C, "Show seklo 20 mg capsule", df[(df.brand == "Seclo")])
for b in multi_brands[3:7]:
    r = brand_rows(b)[brand_rows(b).strength.str.contains(" ")].iloc[0]
    add(C, f"{typo(b)} {num(r.strength)}", df[(df.brand == b) & df.strength.str.startswith(num(r.strength) + " ")])
generic_picks = rng.sample(sorted(GENERIC_TYPOS), 6)
for g in generic_picks:
    r = df[df.generic == g].sample(1, random_state=3).iloc[0]
    add(C, f"{GENERIC_TYPOS[g]} {r.strength} {FORM_PLURAL[r.form]}",
        df[(df.generic == g) & (df.strength == r.strength) & (df.form == r.form)])
for b in multi_brands[7:9]:                 # ambiguous: brand only, several presentations
    add(C, b.lower(), brand_rows(b))
add(C, "salbutamol", df[df.generic == "Salbutamol"])

# ---------------------------------------------------------------- 3. multi-condition comparisons (15)
C = "multi_condition"


def alternatives(rec) -> pd.DataFrame:
    return df[(df.generic == rec.generic) & (df.strength == rec.strength) & (df.form == rec.form)
              & (df.company != rec.company)]


napa = df[(df.brand == "Napa")].iloc[0]
add(C, "Find products matching Napa 500, but from another company.", alternatives(napa))
alt_pool = [r for r in synthetic.sample(frac=1, random_state=5).itertuples() if len(alternatives(r)) >= 1]
used = set()
for r in alt_pool:
    if len(used) == 4:
        break
    if r.brand in used or len(df[df.brand == r.brand]) > 1:   # unambiguous reference only
        continue
    used.add(r.brand)
    add(C, f"Find products matching {r.brand} {num(r.strength)}, but from another company.", alternatives(r))
other_pool = (df.groupby(["generic", "strength", "form"]).size().reset_index(name="n")
                .query("n >= 3").sample(frac=1, random_state=9))
for r in other_pool.head(4).itertuples():
    makers = df[(df.generic == r.generic) & (df.strength == r.strength) & (df.form == r.form)]
    comp = makers.iloc[0].company
    add(C, f"Which companies other than {short(comp)} make {r.generic} {r.strength} {FORM_PLURAL[r.form]}?",
        makers[makers.company != comp])
pairs = (df.groupby(["generic", "strength", "form"]).filter(lambda g: len(g) >= 2)
           .groupby(["generic", "strength", "form"]))
for i, (_, g) in enumerate(list(pairs)[::5][:3]):
    a, b = g.iloc[0], g.iloc[1]
    if len(brand_rows(a.brand)[brand_rows(a.brand).strength == a.strength]) > 1:
        continue
    add(C, f"Compare {a.brand} {a.strength} and {b.brand} {b.strength}.",
        df[df.brand.isin([a.brand, b.brand]) & (df.strength == a.strength) & (df.form == a.form)])
made_by = df[~df.brand.isin(["Napa", "Ace", "Seclo", "Fexo", "Monas"])].sample(frac=1, random_state=21)
for r in made_by.itertuples():
    if sum(row["category"] == C for row in rows) >= 15:
        break
    gold = df[(df.generic == r.generic) & (df.strength == r.strength) & (df.form == r.form) & (df.company == r.company)]
    add(C, f"Show {r.generic} {r.strength} {FORM_PLURAL[r.form]} made by {short(r.company)}.", gold)

# ---------------------------------------------------------------- 4. unsupported (5)
C = "unsupported"
add(C, "What is the dosage of Napa for a child?", None, "out_of_scope", "no dosage data")
add(C, "What are the side effects of Seclo 20 mg?", None, "out_of_scope", "no side-effect data")
add(C, "Which is better for a headache, Napa or Ace?", None, "out_of_scope", "no clinical recommendations")
add(C, "Show Zolpidem 10 mg tablets.", None, "insufficient_evidence", "generic not in database")
add(C, "Find Insulin glargine 100 units pens.", None, "insufficient_evidence", "product not in database")

out = pd.DataFrame(rows)
assert len(out) == 50, out.category.value_counts()
out.to_csv(OUT, index=False)
print(out.category.value_counts().to_string())
print(f"Wrote {len(out)} questions -> {OUT}")
