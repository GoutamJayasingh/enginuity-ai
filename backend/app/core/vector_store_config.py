
from functools import lru_cache
from pathlib import Path

import chromadb


# Persistent storage location
CHROMA_DATA_PATH = (
    Path(__file__).resolve().parents[2] / "chroma_data"
)


@lru_cache(maxsize=1)
def get_chroma_client():
    """
    Return a cached persistent ChromaDB client.

    The client is initialized only when first requested.
    """

    CHROMA_DATA_PATH.mkdir(
        parents=True,
        exist_ok=True
    )

    client = chromadb.PersistentClient(
        path=str(CHROMA_DATA_PATH)
    )

    return client
