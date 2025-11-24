import argparse
import sys
from pathlib import Path


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    sys.path.append(str(repo_root))

    from app.zotero_reader import ZoteroReader, resolve_zotero_dir  # pylint: disable=C0415

    parser = argparse.ArgumentParser(
        description="List a few Zotero items to verify sqlite access"
    )
    parser.add_argument("--limit", type=int, default=5, help="Number of items to show")
    parser.add_argument(
        "--zotero-dir",
        type=Path,
        default=resolve_zotero_dir(),
        help="Path to Zotero data directory (contains zotero.sqlite)",
    )
    args = parser.parse_args()

    reader = ZoteroReader(zotero_dir=args.zotero_dir)
    items = reader.list_items(limit=args.limit)

    for idx, item in enumerate(items, start=1):
        print(f"[{idx}] {item.title or '(no title)'}  ({item.year or 'n/a'})  key={item.key}")
        for att in item.attachments:
            status = "ok" if att.exists else "missing"
            print(f"    attachment: {att.path} [{status}] raw={att.raw_path}")
    if not items:
        print("No items found; check that the Zotero DB is accessible.")


if __name__ == "__main__":
    main()
