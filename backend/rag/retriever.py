"""Policy search with optional local Chroma semantic retrieval."""

import re
from pathlib import Path

from backend.config import POLICY_DIR, ROOT_DIR
from backend.rag.ingest import CHROMA_DIR, COLLECTION_NAME


class PolicyRetriever:
    def __init__(self, policy_dir: Path = POLICY_DIR, persist_dir: Path = CHROMA_DIR):
        self.policy_dir = policy_dir
        self.persist_dir = persist_dir
        self._vector_store = None

    def _load_vector_store(self):
        if self._vector_store is not None:
            return self._vector_store
        if not (self.persist_dir / "chroma.sqlite3").exists():
            return None
        try:
            from langchain_chroma import Chroma
            from langchain_community.embeddings import HuggingFaceEmbeddings
        except ImportError:
            return None
        self._vector_store = Chroma(
            collection_name=COLLECTION_NAME,
            persist_directory=str(self.persist_dir),
            embedding_function=HuggingFaceEmbeddings(
                model_name="sentence-transformers/all-MiniLM-L6-v2"
            ),
        )
        return self._vector_store

    def retrieve(self, query: str, top_k: int = 4) -> list[dict]:
        store = self._load_vector_store()
        if store is not None:
            documents = store.similarity_search(query, k=top_k)
            return [
                self._as_result(document.page_content, document.metadata)
                for document in documents
            ]
        return self._keyword_search(query, top_k)

    def _keyword_search(self, query: str, top_k: int) -> list[dict]:
        terms = set(re.findall(r"[a-z0-9]+", query.lower()))
        ranked = []
        for path in sorted(self.policy_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            sections = re.split(r"(?m)(?=^## )", text)
            for section_text in sections:
                section_text = section_text.strip()
                if not section_text:
                    continue
                title_match = re.search(r"(?m)^# (.+)$", text)
                section_match = re.search(r"(?m)^## (.+)$", section_text)
                words = set(re.findall(r"[a-z0-9]+", section_text.lower()))
                score = len(terms & words)
                if score:
                    ranked.append(
                        (
                            score,
                            self._as_result(
                                section_text,
                                {
                                    "source": path.name,
                                    "title": title_match.group(1) if title_match else path.stem,
                                    "section": section_match.group(1) if section_match else "Overview",
                                    "version": "demo-v1",
                                },
                            ),
                        )
                    )
        ranked.sort(key=lambda item: item[0], reverse=True)
        return [result for _, result in ranked[:top_k]]

    @staticmethod
    def _as_result(content: str, metadata: dict) -> dict:
        return {
            "content": content,
            "source": metadata.get("source", "policy document"),
            "title": metadata.get("title", metadata.get("source", "Demo Store Policy")),
            "section": metadata.get("section", "Policy"),
            "version": metadata.get("version", "demo-v1"),
        }
