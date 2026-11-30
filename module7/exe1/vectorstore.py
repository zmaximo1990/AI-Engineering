"""Local Chroma collection over the closed Taller Norte corpus."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import chromadb
from chromadb.api.models.Collection import Collection
from chromadb.config import Settings
from langchain_openai import OpenAIEmbeddings

ROOT = Path(__file__).resolve().parent
CORPUS_DIR = ROOT / "corpus"
CHROMA_DIR = ROOT / ".chroma"
COLLECTION_NAME = "taller_norte"


@dataclass(frozen=True)
class Passage:
    doc_id: str
    text: str


def load_corpus() -> list[Passage]:
    passages: list[Passage] = []
    for path in sorted(CORPUS_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8").strip()
        if text:
            passages.append(Passage(doc_id=path.name, text=text))
    if not passages:
        raise FileNotFoundError(f"No markdown files in {CORPUS_DIR}")
    return passages


def get_client() -> chromadb.PersistentClient:
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(
        path=str(CHROMA_DIR),
        settings=Settings(anonymized_telemetry=False),
    )


def get_embeddings() -> OpenAIEmbeddings:
    import os

    return OpenAIEmbeddings(
        model=os.environ.get("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
    )


def reset_and_ingest(embeddings: OpenAIEmbeddings | None = None) -> Collection:
    """Replace the collection so a rerun does not mix chunks from an older corpus."""
    client = get_client()
    existing = {item.name for item in client.list_collections()}
    if COLLECTION_NAME in existing:
        client.delete_collection(COLLECTION_NAME)
    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )
    passages = load_corpus()
    embedder = embeddings or get_embeddings()
    vectors = embedder.embed_documents([passage.text for passage in passages])
    collection.upsert(
        ids=[passage.doc_id for passage in passages],
        documents=[passage.text for passage in passages],
        embeddings=vectors,
        metadatas=[{"source": passage.doc_id} for passage in passages],
    )
    return collection


def format_hits(result: dict) -> str:
    documents = (result.get("documents") or [[]])[0]
    metadatas = (result.get("metadatas") or [[]])[0]
    if not documents:
        return "Sin pasajes."
    blocks: list[str] = []
    for document, metadata in zip(documents, metadatas):
        source = (metadata or {}).get("source") or "desconocido"
        blocks.append(f"[{source}]\n{document}")
    return "\n\n".join(blocks)
