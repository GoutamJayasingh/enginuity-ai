
from sqlalchemy.orm import Session

from app.models.meeting_note import MeetingNote
from app.models.project import Project

from app.services.text_chunking_service import chunk_text
from app.services.vector_store_service import get_meeting_notes_collection


def index_meeting_note(
    meeting_note_id: int,
    owner_id: int,
    db: Session
) -> int:
    """
    Validate meeting-note ownership, chunk its content,
    and store the chunks in ChromaDB.
    """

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
        raise ValueError(
            "Meeting note not found or access denied."
        )

    # 2. Prepare the text for indexing.
    source_text = "\n".join([
        f"Meeting title: {meeting_note.title or 'Untitled'}",
        f"Summary: {meeting_note.summary or ''}",
        f"Content: {meeting_note.content or ''}"
    ])

    # 3. Split the text into chunks.
    chunks = chunk_text(source_text)

    # 4. Get the persistent ChromaDB collection.
    collection = get_meeting_notes_collection()

    # 5. Retrieve existing chunks for this note and owner.
    existing = collection.get(
        where={
            "$and": [
                {"meeting_note_id": {"$eq": meeting_note_id}},
                {"owner_id": {"$eq": owner_id}}
            ]
        },
        include=["metadatas"]
    )

    existing_ids = set(existing["ids"])

    # 6. Generate deterministic IDs and metadata.
    chunk_ids = [
        f"meeting-note-{meeting_note_id}-chunk-{index}"
        for index in range(len(chunks))
    ]

    metadatas = [
        {
            "owner_id": owner_id,
            "project_id": meeting_note.project_id,
            "meeting_note_id": meeting_note_id,
            "chunk_index": index,
            "source_type": "meeting_note",
            "title": meeting_note.title or "Untitled"
        }
        for index in range(len(chunks))
    ]

    # 7. Store or update chunks.
    if chunks:
        collection.upsert(
            ids=chunk_ids,
            documents=chunks,
            metadatas=metadatas
        )

    # 8. Remove outdated chunks if the note became shorter.
    current_ids = set(chunk_ids)
    stale_ids = list(existing_ids - current_ids)

    if stale_ids:
        collection.delete(ids=stale_ids)

    return len(chunks)
