"""Semantic store: one record = one chunk, embedded with all-MiniLM-L6-v2 into ChromaDB."""
from __future__ import annotations

import logging
import os
from functools import lru_cache

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import chromadb  # noqa: E402
from chromadb.config import Settings as ChromaSettings  # noqa: E402

from .config import settings  # noqa: E402
from .data_store import all_records, record_text  # noqa: E402

logging.getLogger("chromadb").setLevel(logging.ERROR)


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(settings.embed_model, device="cpu")


def embed(texts: list[str]) -> list[list[float]]:
    return _model().encode(texts, normalize_embeddings=True, batch_size=64, show_progress_bar=False).tolist()


@lru_cache(maxsize=1)
def _client():
    settings.chroma_dir.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(settings.chroma_dir), settings=ChromaSettings(anonymized_telemetry=False))


def _collection():
    return _client().get_or_create_collection(settings.chroma_collection, metadata={"hnsw:space": "cosine"})


def build_index() -> int:
    """Embed every record from the SQL store and (re)build the Chroma collection."""
    client = _client()
    try:
        client.delete_collection(settings.chroma_collection)
    except Exception:  # collection did not exist yet
        pass
    col = _collection()
    recs = list(all_records())
    for start in range(0, len(recs), 256):
        batch = recs[start:start + 256]
        docs = [record_text(r) for r in batch]
        col.add(
            ids=[r["record_id"] for r in batch],
            documents=docs,
            embeddings=embed(docs),
            metadatas=[{k: r[k] for k in ("brand", "generic", "strength", "form", "company")} for r in batch],
        )
    return col.count()


def search(query: str, k: int = 10) -> list[tuple[str, float]]:
    """Return [(record_id, cosine_similarity), ...] best first."""
    res = _collection().query(query_embeddings=embed([query]), n_results=k)
    ids = res["ids"][0]
    dists = res["distances"][0]
    return [(i, round(1.0 - d, 4)) for i, d in zip(ids, dists)]
