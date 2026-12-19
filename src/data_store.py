"""Structured (SQL) store for medicine records.

Works with SQLite (default, zero setup) and MySQL (set DB_URL). Every record is
returned as a plain dict with the keys of :data:`FIELDS`.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Iterable

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .config import settings

FIELDS = ["record_id", "brand", "generic", "strength", "form", "company"]
TABLE = "medicines"


def norm(value: str | None) -> str:
    """Lower-case and strip all whitespace: '500 mg' -> '500mg'."""
    return re.sub(r"\s+", "", (value or "").lower())


def strength_matches(record_strength: str, query_strength: str) -> bool:
    """'500' or '500 mg' matches '500 mg'; '5 mg' matches '5 mg/5 ml' but not '50 mg'."""
    r, q = norm(record_strength), norm(query_strength)
    if not q:
        return True
    if not r.startswith(q):
        return False
    nxt = r[len(q):len(q) + 1]
    return not nxt.isdigit() and nxt != "."


def record_text(rec: dict) -> str:
    """The text chunk that is embedded for one record (one record = one chunk)."""
    return (
        f"Brand: {rec['brand']} | Generic: {rec['generic']} | Strength: {rec['strength']} | "
        f"Form: {rec['form']} | Company: {rec['company']}"
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_engine(settings.db_url, future=True)


def load_csv_to_db(csv_path=None) -> int:
    """(Re)create the medicines table from a CSV export. Returns the row count."""
    df = pd.read_csv(csv_path or settings.data_csv, dtype=str).fillna("")
    missing = set(FIELDS) - set(df.columns)
    if missing:
        raise ValueError(f"CSV is missing columns: {sorted(missing)}")
    df = df[FIELDS].apply(lambda col: col.str.strip())
    df = df.drop_duplicates(subset=["record_id"])
    df.to_sql(TABLE, get_engine(), if_exists="replace", index=False)
    all_records.cache_clear()
    return len(df)


@lru_cache(maxsize=1)
def all_records() -> tuple[dict, ...]:
    with get_engine().connect() as conn:
        rows = conn.execute(text(f"SELECT {', '.join(FIELDS)} FROM {TABLE} ORDER BY record_id")).mappings().all()
    return tuple(dict(r) for r in rows)


def get_by_ids(ids: Iterable[str]) -> list[dict]:
    wanted = set(ids)
    return [r for r in all_records() if r["record_id"] in wanted]


def query(
    brand: str | list[str] | None = None,
    generic: str | None = None,
    strength: str | None = None,
    form: str | None = None,
    company: str | None = None,
    exclude_company: str | None = None,
    limit: int = 200,
) -> list[dict]:
    """Exact structured search. Field comparisons are case/space-insensitive.

    Strength is matched as a prefix (see :func:`strength_matches`) in Python
    because '5 mg' must match '5 mg/5 ml' but not '50 mg'.
    """
    clauses, params = [], {}
    if brand:
        brands = [brand] if isinstance(brand, str) else list(brand)
        keys = []
        for i, b in enumerate(brands):
            params[f"b{i}"] = norm(b)
            keys.append(f":b{i}")
        clauses.append(f"REPLACE(LOWER(brand), ' ', '') IN ({', '.join(keys)})")
    for field, value in (("generic", generic), ("form", form), ("company", company)):
        if value:
            clauses.append(f"REPLACE(LOWER({field}), ' ', '') = :{field}")
            params[field] = norm(value)
    if exclude_company:
        clauses.append("REPLACE(LOWER(company), ' ', '') <> :exclude_company")
        params["exclude_company"] = norm(exclude_company)
    if strength:  # coarse SQL pre-filter, exact check below
        clauses.append("REPLACE(LOWER(strength), ' ', '') LIKE :strength")
        params["strength"] = norm(strength) + "%"

    if not clauses:
        return []
    sql = f"SELECT {', '.join(FIELDS)} FROM {TABLE} WHERE {' AND '.join(clauses)} ORDER BY record_id"
    with get_engine().connect() as conn:
        rows = [dict(r) for r in conn.execute(text(sql), params).mappings().all()]
    if strength:
        rows = [r for r in rows if strength_matches(r["strength"], strength)]
    return rows[:limit]


@lru_cache(maxsize=1)
def vocabulary() -> dict[str, list[str]]:
    """Distinct values per field, used to ground (spell-correct) user terms."""
    recs = all_records()
    return {
        "brand": sorted({r["brand"] for r in recs}),
        "generic": sorted({r["generic"] for r in recs}),
        "company": sorted({r["company"] for r in recs}),
        "form": sorted({r["form"] for r in recs}),
        "strength": sorted({r["strength"] for r in recs}),
    }
