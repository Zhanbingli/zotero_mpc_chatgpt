import argparse
import logging
import sys
from pathlib import Path


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    sys.path.append(str(repo_root))

    from app.ingest import ingest_library  # pylint: disable=C0415
    from app.zotero_reader import resolve_zotero_dir  # pylint: disable=C0415

    parser = argparse.ArgumentParser(description="Ingest Zotero PDFs into Chroma DB")
    parser.add_argument(
        "--zotero-dir",
        type=Path,
        default=resolve_zotero_dir(),
        help="Path to Zotero data directory",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional limit of items to ingest (for quick tests)",
    )
    parser.add_argument(
        "--chroma-path",
        type=Path,
        default=Path("data/chroma"),
        help="Where to store Chroma persistent DB",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Override embedding model (default BAAI/bge-small-en-v1.5)",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    stats = ingest_library(
        zotero_dir=args.zotero_dir,
        limit_items=args.limit,
        chroma_path=args.chroma_path,
        model_name=args.model or None,
    )
    print(
        f"Ingest done: items={stats.items_seen}, attachments={stats.attachments_seen}, "
        f"ingested={stats.attachments_ingested}, chunks={stats.chunks}, failures={stats.failures}"
    )


if __name__ == "__main__":
    main()
