
import logging

from sqlalchemy.orm import Session

from app.models.meeting_note import MeetingNote
from app.models.project import Project

from app.services.meeting_note_ingestion_service import (
    index_meeting_note,
)

from app.services.vector_store_service import (
    get_meeting_notes_collection,
)


logger = logging.getLogger(__name__)


def reconcile_meeting_note_vectors(
    owner_id: int,
    db: Session
) -> dict:
    """
    Reconcile PostgreSQL meeting notes with ChromaDB.

    1. Re-index all existing meeting notes.
    2. Identify ChromaDB records belonging to deleted notes.
    3. Remove orphaned vector records.
    """

    # 1. Retrieve all meeting notes belonging to this owner.
    meeting_notes = (
        db.query(
            MeetingNote.id,
            MeetingNote.project_id
        )
        .join(
            Project,
            MeetingNote.project_id == Project.id
        )
        .filter(
            Project.owner_id == owner_id
        )
        .all()
    )

    valid_note_ids = {
        note.id for note in meeting_notes
    }

    indexed_notes = 0
    failed_notes = 0
    total_chunks = 0

    # 2. Re-index every existing meeting note.
    for note in meeting_notes:
        try:
            chunks = index_meeting_note(
                meeting_note_id=note.id,
                owner_id=owner_id,
                db=db
            )

            indexed_notes += 1
            total_chunks += chunks

        except Exception:
            failed_notes += 1

            logger.exception(
                "Failed to reconcile meeting note %s",
                note.id
            )

    # 3. Retrieve all vectors belonging to this owner.
    collection = get_meeting_notes_collection()

    existing_vectors = collection.get(
        where={
            "$and": [
                {
                    "owner_id": {
                        "$eq": owner_id
                    }
                },
                {
                    "source_type": {
                        "$eq": "meeting_note"
                    }
                }
            ]
        },
        include=["metadatas"]
    )

    # 4. Identify vectors whose source notes no longer exist.
    orphaned_ids = []

    for vector_id, metadata in zip(
        existing_vectors["ids"],
        existing_vectors["metadatas"]
    ):
        meeting_note_id = metadata.get(
            "meeting_note_id"
        )

        if meeting_note_id not in valid_note_ids:
            orphaned_ids.append(vector_id)

    # 5. Delete orphaned vectors.
    if orphaned_ids:
        collection.delete(ids=orphaned_ids)

    logger.info(
        "RAG reconciliation completed for owner %s. "
        "Indexed: %s, Failed: %s, Chunks: %s, "
        "Orphaned vectors removed: %s",
        owner_id,
        indexed_notes,
        failed_notes,
        total_chunks,
        len(orphaned_ids)
    )

    return {
        "total_meeting_notes": len(meeting_notes),
        "indexed_notes": indexed_notes,
        "failed_notes": failed_notes,
        "total_chunks": total_chunks,
        "orphaned_vectors_removed": len(orphaned_ids)
    }
