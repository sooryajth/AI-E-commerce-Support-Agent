"""Build or refresh a persistent Chroma index for versioned Markdown policies."""

from pathlib import Path

from backend.config import POLICY_DIR, ROOT_DIR

COLLECTION_NAME = "demo-store-policies"
CHROMA_DIR = ROOT_DIR / "data" / "chroma"


def ingest(policy_dir: Path = POLICY_DIR, persist_dir: Path = CHROMA_DIR) -> int:
    try:
        from langchain_chroma import Chroma
        from langchain_text_splitters import MarkdownHeaderTextSplitter
        from langchain_community.embeddings import HuggingFaceEmbeddings
    except ImportError as exc:
        raise RuntimeError(
            "Policy indexing requires langchain-chroma, langchain-text-splitters, "
            "langchain-community and sentence-transformers."
        ) from exc

    documents = []
    splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("#", "title"), ("##", "section")]
    )
    for path in sorted(policy_dir.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        metadata = {"source": path.name, "version": "demo-v1"}
        chunks = splitter.split_text(text)
        for document in chunks:
            document.metadata.update(metadata)
        documents.extend(chunks)
    if not documents:
        raise ValueError(f"No Markdown policy documents found in {policy_dir}.")
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    store = Chroma(
        collection_name=COLLECTION_NAME,
        persist_directory=str(persist_dir),
        embedding_function=embeddings,
    )
    store.delete_collection()
    store = Chroma(
        collection_name=COLLECTION_NAME,
        persist_directory=str(persist_dir),
        embedding_function=embeddings,
    )
    store.add_documents(documents)
    return len(documents)


if __name__ == "__main__":
    print(f"Indexed {ingest()} policy sections.")
