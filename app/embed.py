from functools import lru_cache
from typing import List, Sequence

from sentence_transformers import SentenceTransformer


DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"


class Embedder:
    def __init__(self, model_name: str = DEFAULT_MODEL) -> None:
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)

    def embed(self, texts: Sequence[str]) -> List[List[float]]:
        # Returns list of vectors for texts
        return self.model.encode(list(texts), show_progress_bar=False).tolist()


@lru_cache(maxsize=1)
def load_embedder(model_name: str = DEFAULT_MODEL) -> Embedder:
    return Embedder(model_name=model_name)
