from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import chromadb

from app.config import settings


@dataclass
class SearchResult:
    id: str
    text: str
    score: float
    metadata: dict


def load_collection(
    chroma_path: Optional[Path] = None,
    name: Optional[str] = None,
):
    client = chromadb.PersistentClient(path=str(chroma_path or settings.chroma_path))
    return client.get_collection(name=name or settings.chroma_collection)


def search(
    query: str,
    top_k: int = 5,
    chroma_path: Optional[Path] = None,
    name: Optional[str] = None,
) -> List[SearchResult]:
    collection = load_collection(chroma_path=chroma_path, name=name)
    result = collection.query(query_texts=[query], n_results=top_k)

    ids = result.get("ids", [[]])[0]
    docs = result.get("documents", [[]])[0]
    metas = result.get("metadatas", [[]])[0]
    dists = result.get("distances", [[]])[0]

    out: List[SearchResult] = []
    for i, text, meta, dist in zip(ids, docs, metas, dists):
        out.append(
            SearchResult(
                id=i,
                text=text,
                metadata=meta or {},
                score=float(dist) if dist is not None else 0.0,
            )
        )
    return out
