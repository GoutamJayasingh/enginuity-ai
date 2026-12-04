
from app.core.vector_store_config import get_chroma_client
from app.services.embedding_service import get_embedding_function


MEETING_NOTES_COLLECTION = "meeting_notes"


def get_meeting_notes_collection():
    """
    Return the persistent ChromaDB collection
    used for meeting-note embeddings.
    """

    client = get_chroma_client()

    collection = client.get_or_create_collection(
        name=MEETING_NOTES_COLLECTION,
        embedding_function=get_embedding_function(),
        metadata={
            "description": "Enginuity-AI meeting note embeddings",
            "hnsw:space": "cosine"
        }
    )

    return collection
