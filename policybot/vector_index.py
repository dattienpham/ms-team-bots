"""Vector index: embeddings + chromadb persistent store.

Embedding backend (checked in order):
1. Remote OpenAI-compatible API — when EMBEDDING_ENDPOINT_URL is set.
   Uses EMBEDDING_API_KEY, EMBEDDING_MODEL_NAME, EMBEDDING_DIMENSION.
2. Local sentence-transformers — fallback, uses EMBEDDING_MODEL env var.

chromadb persists to VECTOR_INDEX_DIR. Collection name is fixed: "policy_chunks".
"""
import os
from pathlib import Path
from typing import TypedDict

import chromadb
from chromadb.config import Settings


COLLECTION_NAME = "policy_chunks"


class Chunk(TypedDict):
    text: str
    source_pdf: str
    section_path: str
    page: int


class RetrievedChunk(TypedDict):
    text: str
    source_pdf: str
    section_path: str
    page: int
    similarity: float


# ===== Embedding backends =====

def _embed_remote(texts: list[str]) -> list[list[float]]:
    """Call OpenAI-compatible /embeddings endpoint."""
    import httpx

    endpoint = os.environ["EMBEDDING_ENDPOINT_URL"].rstrip("/")
    api_key = os.getenv("EMBEDDING_API_KEY", "")
    model = os.getenv("EMBEDDING_MODEL_NAME", "text-embedding-3-large")
    dim = os.getenv("EMBEDDING_DIMENSION")

    payload: dict = {"model": model, "input": texts}
    if dim:
        payload["dimensions"] = int(dim)

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    r = httpx.post(
        f"{endpoint}/v1/embeddings",
        json=payload,
        headers=headers,
        timeout=60.0,
    )
    r.raise_for_status()
    data = r.json()["data"]
    data.sort(key=lambda x: x["index"])
    return [item["embedding"] for item in data]


def _embed_local(texts: list[str]) -> list[list[float]]:
    """Local sentence-transformers fallback."""
    from sentence_transformers import SentenceTransformer

    global _local_model
    if _local_model is None:
        name = os.getenv("EMBEDDING_MODEL", "distiluse-base-multilingual-cased-v1")
        _local_model = SentenceTransformer(name)
    return _local_model.encode(texts, normalize_embeddings=True).tolist()


_local_model = None


def _embed(texts: list[str]) -> list[list[float]]:
    if os.getenv("EMBEDDING_ENDPOINT_URL"):
        return _embed_remote(texts)
    return _embed_local(texts)


class VectorIndex:
    """Thin wrapper around chromadb persistent client + sentence-transformers model."""

    def __init__(self):
        index_dir = Path(os.getenv("VECTOR_INDEX_DIR", "./vector_index"))
        index_dir.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(index_dir),
            settings=Settings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(self, chunks: list[Chunk]) -> None:
        """Embed and store chunks. Idempotent on chunk text (uses text-hash IDs)."""
        if not chunks:
            return
        texts = [c["text"] for c in chunks]
        embeddings = _embed(texts)
        ids = [f"{c['source_pdf']}|{c['section_path']}|{i}" for i, c in enumerate(chunks)]
        metadatas = [
            {
                "source_pdf": c["source_pdf"],
                "section_path": c["section_path"],
                "page": int(c["page"]),
            }
            for c in chunks
        ]
        self._collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
        )

    def query(
        self,
        text: str,
        k: int = 3,
        min_similarity: float = 0.0,
    ) -> list[RetrievedChunk]:
        """Return top-k most similar chunks (above min_similarity threshold)."""
        if self.count() == 0:
            return []
        emb = _embed([text])
        res = self._collection.query(
            query_embeddings=emb,
            n_results=min(k, self.count()),
        )
        out: list[RetrievedChunk] = []
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]
        for doc, meta, dist in zip(docs, metas, dists):
            similarity = 1.0 - dist
            if similarity < min_similarity:
                continue
            out.append({
                "text": doc,
                "source_pdf": meta.get("source_pdf", ""),
                "section_path": meta.get("section_path", ""),
                "page": int(meta.get("page", 0)),
                "similarity": similarity,
            })
        return out

    def count(self) -> int:
        return self._collection.count()

    def reset(self) -> None:
        """Delete and recreate the collection — wipes all data."""
        try:
            self._client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def close(self) -> None:
        """Release chromadb file handles. Required on Windows before deleting the index dir."""
        try:
            self._client.close()
        except Exception:
            pass
        try:
            # Clear shared system cache so a new instance can reopen the same path.
            self._client.clear_system_cache()
        except Exception:
            pass
