"""Explicit retrieval modes: lexical baseline or Ollama embeddings + Chroma."""

import hashlib
import json
import re

import httpx

from horizon.config import Settings


class Retriever:
    def __init__(self, settings: Settings):
        self.settings = settings

    def documents(self) -> list[dict]:
        return json.loads((self.settings.data_dir / "documents.json").read_text(encoding="utf-8"))

    def embed(self, texts: list[str]) -> list[list[float]]:
        response = httpx.post(
            f"{self.settings.ollama_url}/api/embed",
            json={
                "model": self.settings.embedding_model,
                "input": texts,
                "keep_alive": 0,
            },
            timeout=self.settings.timeout,
        )
        response.raise_for_status()
        return response.json()["embeddings"]

    def collection(self):
        import chromadb
        from chromadb.config import Settings as ChromaSettings

        client = chromadb.PersistentClient(
            path=str(self.settings.data_dir / "chroma"), settings=ChromaSettings(anonymized_telemetry=False)
        )
        # Corpus and model changes select a new index rather than silently mixing vectors.
        signature = hashlib.sha256(
            (json.dumps(self.documents(), sort_keys=True) + self.settings.embedding_model).encode()
        ).hexdigest()[:16]
        return client.get_or_create_collection(
            f"docs-{signature}", embedding_function=None, metadata={"hnsw:space": "cosine"}
        )

    def ingest(self) -> int:
        docs = self.documents()
        collection = self.collection()
        vectors = self.embed([d["title"] + "\n" + d["text"] for d in docs])
        collection.upsert(
            ids=[d["id"] for d in docs],
            embeddings=vectors,
            documents=[d["text"] for d in docs],
            metadatas=[{"asset": d["asset"], "title": d["title"]} for d in docs],
        )
        return len(docs)

    def search(self, query: str, asset: str, limit: int = 4) -> dict:
        docs = [d for d in self.documents() if d["asset"] in (asset, "all")]
        if self.settings.retrieval == "chroma":
            collection = self.collection()
            if collection.count() == 0:
                raise ValueError("Embedding index missing: run python -m horizon ingest first")
            result = collection.query(
                query_embeddings=self.embed([query]),
                n_results=min(limit, len(docs)),
                where={"asset": {"$in": [asset, "all"]}},
                include=["documents", "metadatas", "distances"],
            )
            hits = [
                {"id": sid, "text": body, "title": meta["title"], "distance": distance}
                for sid, body, meta, distance in zip(
                    result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]
                )
            ]
        elif self.settings.retrieval == "lexical":
            terms = set(re.findall(r"[a-z0-9]+", query.lower()))
            scored = [
                (len(terms & set(re.findall(r"[a-z0-9]+", (d["title"] + " " + d["text"]).lower()))), d)
                for d in docs
            ]
            hits = [
                dict(d, score=score)
                for score, d in sorted(scored, key=lambda x: (-x[0], x[1]["id"]))
                if score > 0
            ][:limit]
        else:
            raise ValueError("Unknown retrieval backend")
        return {"mode": self.settings.retrieval, "documents": hits, "synthetic": True}
