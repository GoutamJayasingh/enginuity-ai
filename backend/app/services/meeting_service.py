
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.meeting_note import MeetingNote
from app.models.project import Project

import logging

from app.services.meeting_note_ingestion_service import (
    index_meeting_note,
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



def get_project_meeting_notes(
    project_id: int,
    db: Session
):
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
    db: Session
):
    meeting_note = (
        db.query(MeetingNote)
        .filter(
            MeetingNote.id == meeting_note_id
        )
        .first()
    )

    if not meeting_note:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting note not found."
        )

    return meeting_note