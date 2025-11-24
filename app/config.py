from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Where Chroma persistent DB lives
    chroma_path: Path = Path("data/chroma")
    chroma_collection: str = "zotero"
    # Embedding model name (used during ingestion)
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    # Zotero data directory (contains zotero.sqlite + storage/)
    zotero_dir: Optional[Path] = None

    class Config:
        env_prefix = "ZOTERO_RAG_"
        env_file = ".env"


settings = Settings()
