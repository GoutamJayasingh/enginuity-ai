
from functools import lru_cache

from chromadb.utils.embedding_functions import DefaultEmbeddingFunction


@lru_cache(maxsize=1)
def get_embedding_function():
    """
    Return a cached ChromaDB embedding function.

    Reusing this instance avoids repeatedly initializing
    the embedding function across the application.
    """

    return DefaultEmbeddingFunction()
