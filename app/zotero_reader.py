import os
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional


DEFAULT_ZOTERO_DIR = Path.home() / "zotero"


@dataclass
class Attachment:
    path: Path
    link_mode: int
    exists: bool
    raw_path: str


@dataclass
class ZoteroItem:
    item_id: int
    key: str
    title: Optional[str]
    date: Optional[str]
    attachments: List[Attachment] = field(default_factory=list)

    @property
    def year(self) -> Optional[str]:
        if not self.date:
            return None
        for token in self.date.split():
            if token[:4].isdigit():
                return token[:4]
        return None


class ZoteroReader:
    def __init__(
        self,
        zotero_dir: Path = DEFAULT_ZOTERO_DIR,
        db_filename: str = "zotero.sqlite",
    ) -> None:
        self.zotero_dir = Path(zotero_dir).expanduser()
        self.db_path = self.zotero_dir / db_filename
        self.storage_dir = self.zotero_dir / "storage"

    def connect(self) -> sqlite3.Connection:
        # Use read-only to avoid touching the live Zotero DB
        uri = f"file:{self.db_path}?mode=ro"
        return sqlite3.connect(uri, uri=True)

    def _field_ids(self, conn: sqlite3.Connection) -> Dict[str, int]:
        rows = conn.execute("SELECT fieldID, fieldName FROM fields").fetchall()
        return {name: fid for fid, name in rows}

    def _attachment_type_id(self, conn: sqlite3.Connection) -> int:
        row = conn.execute(
            "SELECT itemTypeID FROM itemTypes WHERE typeName = ?", ("attachment",)
        ).fetchone()
        return row[0] if row else -1

    def _attachments_by_parent(
        self, conn: sqlite3.Connection, parent_ids: Iterable[int]
    ) -> Dict[int, List[Attachment]]:
        parent_ids = list(parent_ids)
        if not parent_ids:
            return {}
        placeholders = ",".join("?" for _ in parent_ids)
        sql = f"""
            SELECT ia.parentItemID, ia.path, ia.linkMode, att.key
            FROM itemAttachments ia
            JOIN items att ON att.itemID = ia.itemID
            WHERE ia.parentItemID IN ({placeholders})
        """
        out: Dict[int, List[Attachment]] = {}
        for parent_id, raw_path, link_mode, attachment_key in conn.execute(
            sql, parent_ids
        ):
            resolved = self._resolve_attachment_path(raw_path, attachment_key)
            out.setdefault(parent_id, []).append(
                Attachment(
                    path=resolved,
                    link_mode=link_mode or 0,
                    exists=resolved.exists(),
                    raw_path=raw_path,
                )
            )
        return out

    def _resolve_attachment_path(self, raw_path: str, attachment_key: str) -> Path:
        # Common Zotero formats: "storage:KEY/file.pdf" for stored copies,
        # absolute paths for linked files, relative paths for older entries.
        if not raw_path:
            return self.storage_dir / attachment_key
        if raw_path.startswith("storage:"):
            rel = raw_path.split("storage:", 1)[1]
            return self.storage_dir / rel
        if raw_path.startswith("attachments:"):
            rel = raw_path.split("attachments:", 1)[1]
            return self.storage_dir / rel
        if raw_path.startswith("file:"):
            return Path(raw_path[5:])
        if raw_path.startswith("~"):
            return Path(raw_path).expanduser()
        if raw_path.startswith("/"):
            return Path(raw_path)
        # Fallback: treat as relative to storage dir
        return self.storage_dir / raw_path

    def list_items(self, limit: int = 5) -> List[ZoteroItem]:
        if not self.db_path.exists():
            raise FileNotFoundError(f"Zotero DB not found at {self.db_path}")

        with self.connect() as conn:
            fields = self._field_ids(conn)
            attachment_type_id = self._attachment_type_id(conn)

            title_field = fields.get("title")
            date_field = fields.get("date")
            sql = f"""
                SELECT i.itemID, i.key,
                       vt.value AS title,
                       vd.value AS date
                FROM items i
                LEFT JOIN itemData dt ON dt.itemID = i.itemID AND dt.fieldID = ?
                LEFT JOIN itemDataValues vt ON vt.valueID = dt.valueID
                LEFT JOIN itemData dd ON dd.itemID = i.itemID AND dd.fieldID = ?
                LEFT JOIN itemDataValues vd ON vd.valueID = dd.valueID
                WHERE i.itemTypeID != ?
                ORDER BY i.dateAdded DESC
                LIMIT ?
            """
            rows = conn.execute(
                sql, (title_field, date_field, attachment_type_id, limit)
            ).fetchall()
            parent_ids = [row[0] for row in rows]
            attachments = self._attachments_by_parent(conn, parent_ids)

        items: List[ZoteroItem] = []
        for item_id, key, title, date in rows:
            items.append(
                ZoteroItem(
                    item_id=item_id,
                    key=key,
                    title=title,
                    date=date,
                    attachments=attachments.get(item_id, []),
                )
            )
        return items


def resolve_zotero_dir(env_var: str = "ZOTERO_DIR") -> Path:
    # Allow overriding via env var; fallback to ~/zotero
    override = os.environ.get(env_var)
    return Path(override).expanduser() if override else DEFAULT_ZOTERO_DIR
