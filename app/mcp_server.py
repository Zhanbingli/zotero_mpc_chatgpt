import logging
from typing import Any, Dict, List

from mcp.server.fastmcp import FastMCP, NotificationLevel

from app.answer import build_answer
from app.retriever import search

logger = logging.getLogger(__name__)
mcp = FastMCP("zotero-rag")


@mcp.tool()
def search_zotero(query: str, top_k: int = 5) -> Dict[str, Any]:
    """Semantic search over Zotero chunks; cite with returned ids."""
    results = search(query, top_k=top_k)
    payload: List[Dict[str, Any]] = []
    for idx, res in enumerate(results, start=1):
        payload.append(
            {
                "id": f"#{idx}",
                "score": res.score,
                "text": res.text,
                "metadata": res.metadata,
            }
        )
    if not payload:
        mcp.send_message("No results found; ensure ingestion and local attachments.", level=NotificationLevel.warn)
    return {"results": payload}


@mcp.tool()
def answer_zotero(query: str, top_k: int = 5) -> Dict[str, Any]:
    """Retrieve context and draft citations for the model to answer with."""
    payload = build_answer(query=query, top_k=top_k)
    if not payload.context:
        mcp.send_message("No context retrieved; answer should acknowledge no sources.", level=NotificationLevel.info)
    return {
        "query": payload.query,
        "answer": payload.answer,
        "citations": payload.citations,
        "context": payload.context,
        "instructions": "Use context to answer and cite by id (e.g., #1). If nothing retrieved, say so.",
    }


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
    mcp.run()


if __name__ == "__main__":
    main()
