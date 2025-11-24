import logging
from typing import Any, Dict, List

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.answer import AnswerPayload, build_answer
from app.config import Settings, settings
from app.retriever import SearchResult, search

logger = logging.getLogger(__name__)

app = FastAPI(title="Zotero RAG Service", version="0.1.0")

# Allow local tools/browsers to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_settings() -> Settings:
    return settings


class SearchResponse(BaseModel):
    results: List[Dict[str, Any]]


class AnswerResponse(BaseModel):
    query: str
    answer: str
    citations: List[Dict[str, Any]]
    context: List[Dict[str, Any]]


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/search", response_model=SearchResponse)
def search_endpoint(
    q: str = Query(..., description="Search query"),
    top_k: int = Query(5, le=20),
    cfg: Settings = Depends(get_settings),
) -> SearchResponse:
    try:
        results: List[SearchResult] = search(query=q, top_k=top_k, chroma_path=cfg.chroma_path, name=cfg.chroma_collection)
    except Exception as exc:  # pylint: disable=broad-except
        logger.exception("Search failed: %s", exc)
        raise HTTPException(status_code=500, detail="Search failed") from exc

    payload = []
    for res in results:
        payload.append(
            {
                "id": res.id,
                "score": res.score,
                "text": res.text,
                "metadata": res.metadata,
            }
        )
    return SearchResponse(results=payload)


@app.post("/answer", response_model=AnswerResponse)
def answer_endpoint(
    body: Dict[str, Any],
    cfg: Settings = Depends(get_settings),
) -> AnswerResponse:
    query = body.get("query")
    top_k = int(body.get("top_k", 5))
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    try:
        payload: AnswerPayload = build_answer(query=query, top_k=top_k)
    except Exception as exc:  # pylint: disable=broad-except
        logger.exception("Answer failed: %s", exc)
        raise HTTPException(status_code=500, detail="Answer failed") from exc

    return AnswerResponse(
        query=payload.query,
        answer=payload.answer,
        citations=payload.citations,
        context=payload.context,
    )


# CLI entrypoint: uvicorn app.api:app --reload --port 8000
