
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.meeting_note import MeetingNote
from app.models.project import Project

import logging

from app.services.meeting_note_ingestion_service import (
    index_meeting_note,
)

from app.services.vector_store_service import (
    get_meeting_notes_collection,
)

logger = logging.getLogger(__name__)


def create_meeting_note(
    title: str,
    content: str,
    project_id: int,
    owner_id: int,
    db: Session
):
    # 1. Verify project ownership.
    project = (
        db.query(Project.id)
        .filter(
            Project.id == project_id,
            Project.owner_id == owner_id
        )
        .first()
    )

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or access denied."
        )

    # 2. Create the meeting note.
    meeting_note = MeetingNote(
        title=title,
        content=content,
        project_id=project_id
    )

    db.add(meeting_note)
    db.commit()
    db.refresh(meeting_note)

    # 3. Automatically index the meeting note in ChromaDB.
    try:
        indexed_chunks = index_meeting_note(
            meeting_note_id=meeting_note.id,
            owner_id=owner_id,
            db=db
        )

        logger.info(
            "Meeting note %s indexed successfully: %s chunks",
            meeting_note.id,
            indexed_chunks
        )

    except Exception:
        # The PostgreSQL record is already committed.
        # Preserve successful note creation and log the indexing failure.
        logger.exception(
            "Failed to index meeting note %s in ChromaDB",
            meeting_note.id
        )

    return meeting_note


def update_meeting_note(
    meeting_note_id: int,
    title: str,
    content: str,
    owner_id: int,
    db: Session
):
    # 1. Retrieve the meeting note only if its project
    # belongs to the authenticated user.
    meeting_note = (
        db.query(MeetingNote)
        .join(
            Project,
            MeetingNote.project_id == Project.id
        )
        .filter(
            MeetingNote.id == meeting_note_id,
            Project.owner_id == owner_id
        )
        .first()
    )

    if meeting_note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting note not found or access denied."
        )

    # 2. Update the meeting-note fields.
    meeting_note.title = title
    meeting_note.content = content

    db.commit()
    db.refresh(meeting_note)

    # 3. Re-index the updated meeting note.
    try:
        indexed_chunks = index_meeting_note(
            meeting_note_id=meeting_note.id,
            owner_id=owner_id,
            db=db
        )

        logger.info(
            "Updated meeting note %s re-indexed: %s chunks",
            meeting_note.id,
            indexed_chunks
        )

    except Exception:
        logger.exception(
            "Failed to re-index updated meeting note %s",
            meeting_note.id
        )

    return meeting_note

def delete_meeting_note(
    meeting_note_id: int,
    owner_id: int,
    db: Session
):
    """
    Delete an authorized meeting note and its vector records.
    """

    # 1. Verify that the meeting note belongs to the user.
    meeting_note = (
        db.query(MeetingNote)
        .join(
            Project,
            MeetingNote.project_id == Project.id
        )
        .filter(
            MeetingNote.id == meeting_note_id,
            Project.owner_id == owner_id
        )
        .first()
    )

    if meeting_note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting note not found or access denied."
        )

    deleted_note = {
        "id": meeting_note.id,
        "title": meeting_note.title
    }

    # 2. Delete the PostgreSQL record.
    # Related decisions, action items, blockers and risks
    # are handled by the configured SQLAlchemy cascades.
    db.delete(meeting_note)
    db.commit()

    # 3. Remove associated ChromaDB records.
    try:
        collection = get_meeting_notes_collection()

        existing = collection.get(
            where={
                "$and": [
                    {
                        "meeting_note_id": {
                            "$eq": meeting_note_id
                        }
                    },
                    {
                        "owner_id": {
                            "$eq": owner_id
                        }
                    }
                ]
            }
        )

        if existing["ids"]:
            collection.delete(ids=existing["ids"])

        logger.info(
            "Deleted meeting note %s and %s vector records",
            meeting_note_id,
            len(existing["ids"])
        )

    except Exception:
        logger.exception(
            "Failed to delete ChromaDB records for meeting note %s",
            meeting_note_id
        )

    return deleted_note


def get_project_meeting_notes(
    project_id: int,
    owner_id: int,
    db: Session
):
    # 1. Verify project ownership.
    project = (
        db.query(Project.id)
        .filter(
            Project.id == project_id,
            Project.owner_id == owner_id
        )
        .first()
    )

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or access denied."
        )

    # 2. Retrieve meeting notes belonging to the project.
    meeting_notes = (
        db.query(MeetingNote)
        .filter(
            MeetingNote.project_id == project_id
        )
        .order_by(
            MeetingNote.created_at.desc()
        )
        .all()
    )

    return meeting_notes

def get_meeting_note(
    meeting_note_id: int,
    owner_id: int,
    db: Session
):
    # 1. Retrieve the meeting note only if its project
    # belongs to the authenticated owner.
    meeting_note = (
        db.query(MeetingNote)
        .join(
            Project,
            MeetingNote.project_id == Project.id
        )
        .filter(
            MeetingNote.id == meeting_note_id,
            Project.owner_id == owner_id
        )
        .first()
    )

    if meeting_note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting note not found or access denied."
        )

    return meeting_note

