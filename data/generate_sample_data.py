"""Generate the synthetic sample medicine corpus used by this repository.

The real project corpus (~35,000 records exported from our MySQL database) is
not published. This script creates a small, reproducible corpus with the SAME
schema so the full pipeline, demo and evaluation can be run by anyone.

* A handful of widely known brand/company pairs are included as "anchor"
  records (e.g. Napa / Beximco) so the examples from the proposal work.
* Every other brand name and every company name below is FICTIONAL.
* There is no dosage, price, indication or side-effect data on purpose.

Usage:
    python data/generate_sample_data.py            # writes data/medicines_sample.csv
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

from rapidfuzz import fuzz

SEED = 506
OUT = Path(__file__).with_name("medicines_sample.csv")

# generic -> list of (form, strength) presentations
PRESENTATIONS: dict[str, list[tuple[str, str]]] = {
    "Paracetamol": [("Tablet", "500 mg"), ("Tablet", "650 mg"), ("Syrup", "120 mg/5 ml"), ("Suppository", "125 mg")],
    "Omeprazole": [("Capsule", "20 mg"), ("Capsule", "40 mg")],
    "Esomeprazole": [("Tablet", "20 mg"), ("Tablet", "40 mg")],
    "Pantoprazole": [("Tablet", "20 mg"), ("Tablet", "40 mg")],
    "Cetirizine": [("Tablet", "10 mg"), ("Syrup", "5 mg/5 ml")],
    "Levocetirizine": [("Tablet", "5 mg")],
    "Fexofenadine": [("Tablet", "120 mg"), ("Tablet", "180 mg")],
    "Montelukast": [("Tablet", "10 mg"), ("Chewable Tablet", "5 mg")],
    "Metformin": [("Tablet", "500 mg"), ("Tablet", "850 mg")],
    "Gliclazide": [("Tablet", "80 mg")],
    "Amlodipine": [("Tablet", "5 mg"), ("Tablet", "10 mg")],
    "Losartan": [("Tablet", "50 mg")],
    "Atorvastatin": [("Tablet", "10 mg"), ("Tablet", "20 mg")],
    "Rosuvastatin": [("Tablet", "10 mg")],
    "Clopidogrel": [("Tablet", "75 mg")],
    "Azithromycin": [("Tablet", "500 mg"), ("Suspension", "200 mg/5 ml")],
    "Amoxicillin": [("Capsule", "500 mg"), ("Suspension", "125 mg/5 ml")],
    "Ciprofloxacin": [("Tablet", "500 mg")],
    "Ibuprofen": [("Tablet", "400 mg")],
    "Diclofenac": [("Tablet", "50 mg"), ("Gel", "1%")],
    "Domperidone": [("Tablet", "10 mg")],
    "Salbutamol": [("Inhaler", "100 mcg"), ("Syrup", "2 mg/5 ml")],
}

# Fictional manufacturers used for all synthetic brands.
FICTIONAL_COMPANIES = [
    "Novacare Pharma",
    "Meghna Labs",
    "Padma Pharmaceuticals",
    "Sundarban Healthcare",
    "Jamuna Life Sciences",
    "Karnaphuli Pharma",
    "Teesta Drugs",
    "Rupsha Biotech",
    "Surma Pharma",
    "Kushiara Laboratories",
    "Dhaleshwari Remedies",
    "Madhumati Medicare",
]

# Well-known anchor records (brand, generic, strength, form, company).
ANCHORS = [
    ("Napa", "Paracetamol", "500 mg", "Tablet", "Beximco Pharmaceuticals"),
    ("Ace", "Paracetamol", "500 mg", "Tablet", "Square Pharmaceuticals"),
    ("Seclo", "Omeprazole", "20 mg", "Capsule", "Square Pharmaceuticals"),
    ("Fexo", "Fexofenadine", "120 mg", "Tablet", "Square Pharmaceuticals"),
    ("Monas", "Montelukast", "10 mg", "Tablet", "ACME Laboratories"),
]

ONSETS = ["B", "C", "D", "F", "G", "K", "L", "M", "N", "P", "R", "S", "T", "V", "Z", "Br", "Cl", "Pr", "Tr", "Gl"]
VOWELS = ["a", "e", "i", "o", "u"]
CODAS = ["x", "n", "l", "r", "m", "s", "c", "d", "t", "v"]
ENDINGS = ["", "a", "o", "in", "ex", "ol", "ix", "on", "ar", "us", "en", "id"]


def make_brand(rng: random.Random, taken: list[str]) -> str:
    """Create a pronounceable fictional brand clearly distinct from existing ones."""
    blocked = [t.lower() for t in taken] + [g.lower() for g in PRESENTATIONS]
    while True:
        name = rng.choice(ONSETS) + rng.choice(VOWELS) + rng.choice(CODAS) + rng.choice(ENDINGS)
        if rng.random() < 0.35:
            name += rng.choice(VOWELS) + rng.choice(CODAS)
        if not 4 <= len(name) <= 9:
            continue
        low = name.lower()
        # keep brands far apart so a one-letter typo cannot land on another brand
        if all(fuzz.ratio(low, b) < 67 for b in blocked):
            return name


def main() -> None:
    rng = random.Random(SEED)
    rows: list[dict[str, str]] = []
    brands_taken = [a[0] for a in ANCHORS]

    for brand, generic, strength, form, company in ANCHORS:
        rows.append(dict(brand=brand, generic=generic, strength=strength, form=form, company=company))

    for generic, presentations in PRESENTATIONS.items():
        for company in FICTIONAL_COMPANIES:
            if rng.random() > 0.80:          # not every company sells every generic
                continue
            brand = make_brand(rng, brands_taken)
            brands_taken.append(brand)
            chosen = [p for p in presentations if rng.random() < 0.75] or [presentations[0]]
            for form, strength in chosen:
                rows.append(dict(brand=brand, generic=generic, strength=strength, form=form, company=company))

    rows.sort(key=lambda r: (r["generic"], r["brand"], r["form"], r["strength"]))
    # anchors first so MED-0001 is always Napa (matches the proposal example)
    anchor_rank = {(a[0], a[2]): i for i, a in enumerate(ANCHORS)}
    rows.sort(key=lambda r: anchor_rank.get((r["brand"], r["strength"]), len(ANCHORS)))

    with OUT.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["record_id", "brand", "generic", "strength", "form", "company"])
        writer.writeheader()
        for i, row in enumerate(rows, start=1):
            writer.writerow({"record_id": f"MED-{i:04d}", **row})

    print(f"Wrote {len(rows)} records, {len(set(brands_taken))} brands -> {OUT}")


if __name__ == "__main__":
    main()
