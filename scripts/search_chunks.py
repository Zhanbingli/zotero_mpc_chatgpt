import argparse
import sys
from pathlib import Path


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    sys.path.append(str(repo_root))

    from app.retriever import search  # pylint: disable=C0415

    parser = argparse.ArgumentParser(description="Search ingested Zotero chunks")
    parser.add_argument("query", type=str, help="Search query")
    parser.add_argument("--top-k", type=int, default=5, help="Number of results")
    parser.add_argument(
        "--chroma-path",
        type=Path,
        default=Path("data/chroma"),
        help="Path to Chroma DB",
    )
    args = parser.parse_args()

    results = search(args.query, top_k=args.top_k, chroma_path=args.chroma_path)
    if not results:
        print("No results found. Make sure you ran ingest and have attachments downloaded.")
        return

    for idx, res in enumerate(results, start=1):
        meta = res.metadata
        title = meta.get("title", "")
        year = meta.get("year", "")
        page = meta.get("page", "")
        path = meta.get("path", "")
        print(f"[{idx}] score={res.score:.4f}  {title} ({year}) p.{page}")
        print(f"    {path}")
        snippet = res.text.replace("\n", " ")
        print(f"    {snippet[:300]}...")


if __name__ == "__main__":
    main()
