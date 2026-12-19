"""Ingestion pipeline: CSV export -> SQL table -> embeddings in ChromaDB.

    python -m src.ingest                       # uses DATA_CSV (default: data/medicines_sample.csv)
    python -m src.ingest --csv my_export.csv   # your own export with the same columns

Steps (as in the proposal): export & clean records, one record = one text
chunk, embed + index in ChromaDB, keep record ID as the evidence key.
"""
from __future__ import annotations

import argparse
import time

from . import data_store, vector_store
from .config import settings


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", default=str(settings.data_csv), help="CSV with columns " + ", ".join(data_store.FIELDS))
    args = ap.parse_args()

    t0 = time.perf_counter()
    n = data_store.load_csv_to_db(args.csv)
    print(f"[1/2] Loaded {n} records into {settings.db_url.split('://')[0]} table '{data_store.TABLE}'")
    m = vector_store.build_index()
    print(f"[2/2] Embedded {m} records with {settings.embed_model} into ChromaDB at {settings.chroma_dir}")
    print(f"Done in {time.perf_counter() - t0:.1f}s")


if __name__ == "__main__":
    main()
