import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional

import chromadb
from chromadb.utils import embedding_functions
from pypdf import PdfReader

from app.embed import DEFAULT_MODEL, load_embedder
from app.zotero_reader import Attachment, ZoteroItem, ZoteroReader, resolve_zotero_dir

logger = logging.getLogger(__name__)


@dataclass
class Chunk:
    doc_id: str
    text: str
    item_key: str
    title: Optional[str]
    year: Optional[str]
    page: int
    path: Path


@dataclass
class IngestStats:
    items_seen: int = 0
    attachments_seen: int = 0
    attachments_ingested: int = 0
    chunks: int = 0
    failures: int = 0


def chunk_text(text: str, max_chars: int = 1200, overlap: int = 200) -> List[str]:
    # Simple char-based chunking for now; token-based could be added later.
    text = text.replace("\u0000", " ").strip()
    if len(text) <= max_chars:
        return [text] if text else []
    chunks: List[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        start = end - overlap
    return chunks


def extract_pdf_chunks(path: Path) -> Iterable[Chunk]:
    reader = PdfReader(str(path))
    for page_index, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        for idx, chunk in enumerate(chunk_text(text)):
            doc_id = f"{path.name}-p{page_index+1}-c{idx}"
            yield doc_id, chunk, page_index + 1


def build_chroma_client(db_path: Path) -> chromadb.PersistentClient:
    db_path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(db_path))


def ingest_attachment(
    item: ZoteroItem,
    attachment: Attachment,
    collection,
    stats: IngestStats,
) -> None:
    if not attachment.path.exists():
        logger.warning("Attachment missing: %s", attachment.path)
        stats.failures += 1
        return
    if attachment.path.suffix.lower() != ".pdf":
        logger.info("Skip non-PDF attachment: %s", attachment.path)
        return

    try:
        chunks: List[Chunk] = []
        for doc_id, text, page_number in extract_pdf_chunks(attachment.path):
            chunks.append(
                Chunk(
                    doc_id=doc_id,
                    text=text,
                    item_key=item.key,
                    title=item.title,
                    year=item.year,
                    page=page_number,
                    path=attachment.path,
                )
            )
        if not chunks:
            logger.warning("No text extracted from %s", attachment.path)
            return

        ids = []
        texts = []
        metadatas = []
        for chunk in chunks:
            # Unique ID using item key + hash to avoid collisions if rerun
            chunk_hash = hashlib.sha1(chunk.text.encode("utf-8")).hexdigest()[:10]
            ids.append(f"{chunk.item_key}-{chunk.page}-{chunk_hash}")
            texts.append(chunk.text)
            metadatas.append(
                {
                    "item_key": chunk.item_key,
                    "title": chunk.title or "",
                    "year": chunk.year or "",
                    "page": chunk.page,
                    "path": str(chunk.path),
                }
            )

        collection.add(ids=ids, documents=texts, metadatas=metadatas)
        stats.attachments_ingested += 1
        stats.chunks += len(chunks)
    except Exception as exc:  # pylint: disable=broad-except
        logger.exception("Failed to ingest %s: %s", attachment.path, exc)
        stats.failures += 1


def ingest_library(
    zotero_dir: Optional[Path] = None,
    limit_items: Optional[int] = None,
    chroma_path: Path = Path("data/chroma"),
    model_name: str = DEFAULT_MODEL,
) -> IngestStats:
    model_name = model_name or DEFAULT_MODEL
    reader = ZoteroReader(zotero_dir=zotero_dir or resolve_zotero_dir())
    items = reader.list_items(limit=limit_items or 10_000)

    stats = IngestStats(items_seen=len(items))

    embedder = load_embedder(model_name=model_name)
    client = build_chroma_client(chroma_path)
    embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=embedder.model_name
    )
    collection = client.get_or_create_collection(
        name="zotero", embedding_function=embedding_fn
    )

    for item in items:
        stats.attachments_seen += len(item.attachments)
        for attachment in item.attachments:
            ingest_attachment(item, attachment, collection, stats)

    return stats
