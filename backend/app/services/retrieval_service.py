
from sqlalchemy.orm import Session

from app.models.project import Project
from app.services.vector_store_service import get_meeting_notes_collection


def retrieve_relevant_meeting_notes(
    query: str,
    project_id: int,
    owner_id: int,
    db: Session,
    n_results: int = 5
) -> list[dict]:
    """
    Retrieve semantically relevant meeting-note chunks
    belonging to an authenticated user and project.
    """

    # 1. Validate the query.
    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if n_results <= 0:
        raise ValueError("n_results must be greater than zero.")

    # 2. Verify project ownership in PostgreSQL.
    project = (
        db.query(Project.id)
        .filter(
            Project.id == project_id,
            Project.owner_id == owner_id
        )
        .first()
    )

    if project is None:
        raise ValueError("Project not found or access denied.")

    # 3. Get the persistent vector collection.
    collection = get_meeting_notes_collection()

    total_records = collection.count()

    if total_records == 0:
        return []

    # 4. Search only within the authenticated user's project.
    results = collection.query(
        query_texts=[query],
        n_results=min(n_results, total_records),
        where={
            "$and": [
                {"owner_id": {"$eq": owner_id}},
                {"project_id": {"$eq": project_id}}
            ]
        },
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    # 5. Format the retrieved results.
    retrieved_chunks = []

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    for index, document in enumerate(documents):
        retrieved_chunks.append({
            "document": document,
            "metadata": metadatas[index],
            "distance": distances[index]
        })

    return retrieved_chunks
