from dataclasses import dataclass
from typing import List

from app.retriever import SearchResult, search


@dataclass
class AnswerPayload:
    query: str
    answer: str
    citations: List[dict]
    context: List[dict]


def build_answer(
    query: str,
    top_k: int = 5,
) -> AnswerPayload:
    """Naive RAG assembler: retrieves chunks and returns them with a stitched draft.

    The client (ChatGPT or UI) can use the returned context to ask the LLM to
    formulate a final answer with citations.
    """
    results: List[SearchResult] = search(query, top_k=top_k)
    citations = []
    for idx, res in enumerate(results, start=1):
        meta = res.metadata
        citations.append(
            {
                "id": f"#{idx}",
                "title": meta.get("title", ""),
                "year": meta.get("year", ""),
                "page": meta.get("page", ""),
                "path": meta.get("path", ""),
                "score": res.score,
            }
        )

    context = []
    for idx, res in enumerate(results, start=1):
        context.append(
            {
                "ref": f"#{idx}",
                "text": res.text,
                "path": res.metadata.get("path", ""),
                "page": res.metadata.get("page", ""),
                "title": res.metadata.get("title", ""),
                "year": res.metadata.get("year", ""),
            }
        )

    draft_lines = ["Use the citations to answer:", ""]
    for c, ctx in zip(citations, context):
        draft_lines.append(
            f"{c['id']} {ctx['title']} ({ctx['year']}), p.{ctx['page']} → {ctx['text'][:300]}..."
        )

    draft = "\n".join(draft_lines)
    return AnswerPayload(query=query, answer=draft, citations=citations, context=context)
