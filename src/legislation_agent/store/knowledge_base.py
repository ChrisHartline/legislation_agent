"""ChromaDB-backed knowledge base for legislation chunks."""

from __future__ import annotations

import chromadb
from chromadb.config import Settings

from legislation_agent.config import KB_DIR


class KnowledgeBase:
    COLLECTION_NAME = "legislation"

    def __init__(self) -> None:
        self._client = chromadb.PersistentClient(
            path=str(KB_DIR),
            settings=Settings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(self, chunks: list[dict]) -> int:
        if not chunks:
            return 0

        existing_ids = set(
            self._collection.get(ids=[c["id"] for c in chunks])["ids"]
        )
        new_chunks = [c for c in chunks if c["id"] not in existing_ids]
        if not new_chunks:
            return 0

        self._collection.add(
            ids=[c["id"] for c in new_chunks],
            documents=[c["text"] for c in new_chunks],
            metadatas=[c["metadata"] for c in new_chunks],
        )
        return len(new_chunks)

    def search(
        self,
        query: str,
        n_results: int = 5,
        bill_filter: str | None = None,
    ) -> list[dict]:
        where = None
        if bill_filter:
            where = {"bill_number": {"$eq": bill_filter}}

        results = self._collection.query(
            query_texts=[query],
            n_results=min(n_results, self._collection.count() or 1),
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        output = []
        if not results["ids"] or not results["ids"][0]:
            return output

        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            output.append(
                {
                    "text": doc,
                    "metadata": meta,
                    "relevance_score": round(1.0 - dist, 4),
                }
            )
        return output

    def has_bill(self, bill_number: str) -> bool:
        results = self._collection.get(
            where={"bill_number": {"$eq": bill_number}},
            limit=1,
        )
        return len(results["ids"]) > 0

    def get_bills(self) -> list[dict]:
        if self._collection.count() == 0:
            return []
        results = self._collection.get(include=["metadatas"])
        seen: dict[str, dict] = {}
        for meta in results["metadatas"]:
            bill_num = meta.get("bill_number", "")
            if bill_num and bill_num not in seen:
                seen[bill_num] = {
                    "bill_number": bill_num,
                    "congress": meta.get("congress", ""),
                    "sponsor": meta.get("sponsor", ""),
                    "status": meta.get("status", ""),
                    "retrieved_date": meta.get("retrieved_date", ""),
                }
        return list(seen.values())

    def stats(self) -> dict:
        total = self._collection.count()
        bills = self.get_bills()
        return {
            "total_chunks": total,
            "total_bills": len(bills),
            "bills": bills,
        }
