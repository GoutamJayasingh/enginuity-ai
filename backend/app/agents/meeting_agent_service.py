
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.meeting_note import MeetingNote
from app.models.meeting_decision import MeetingDecision
from app.models.meeting_action_item import MeetingActionItem
from app.models.meeting_blocker import MeetingBlocker
from app.models.meeting_risk import MeetingRisk


def analyze_project_meetings(
    db: Session,
    project_id: int,
    authenticated_user_id: int,
) -> dict:
    """
    Retrieve meeting notes and their associated intelligence
    for a project owned by the authenticated user.
    """

    # 1. Verify project ownership.
    project = (
        db.query(Project)
        .filter(
            Project.id == project_id,
            Project.owner_id == authenticated_user_id,
        )
        .first()
    )

    if not project:
        raise PermissionError(
            "Project not found or access denied."
        )

    # 2. Retrieve meeting notes belonging to the project.
    meeting_notes = (
        db.query(MeetingNote)
        .filter(MeetingNote.project_id == project_id)
        .order_by(MeetingNote.created_at.desc())
        .all()
    )

    meeting_note_ids = [note.id for note in meeting_notes]

    # 3. Retrieve associated intelligence records.
    decisions = []
    action_items = []
    blockers = []
    risks = []

    if meeting_note_ids:
        decisions = (
            db.query(MeetingDecision)
            .filter(
                MeetingDecision.meeting_note_id.in_(meeting_note_ids)
            )
            .all()
        )

        action_items = (
            db.query(MeetingActionItem)
            .filter(
                MeetingActionItem.meeting_note_id.in_(meeting_note_ids)
            )
            .all()
        )

        blockers = (
            db.query(MeetingBlocker)
            .filter(
                MeetingBlocker.meeting_note_id.in_(meeting_note_ids)
            )
            .all()
        )

        risks = (
            db.query(MeetingRisk)
            .filter(
                MeetingRisk.meeting_note_id.in_(meeting_note_ids)
            )
            .all()
        )

    # 4. Organize intelligence records by meeting.
    intelligence_by_meeting = {
        note_id: {
            "decisions": [],
            "action_items": [],
            "blockers": [],
            "risks": [],
        }
        for note_id in meeting_note_ids
    }

    for decision in decisions:
        intelligence_by_meeting[
            decision.meeting_note_id
        ]["decisions"].append({
            "decision": decision.decision,
            "created_at": (
                decision.created_at.isoformat()
                if decision.created_at else None
            ),
        })

    for item in action_items:
        intelligence_by_meeting[
            item.meeting_note_id
        ]["action_items"].append({
            "action_item": item.action_item,
            "assignee": item.assignee,
            "due_date": (
                item.due_date.isoformat()
                if item.due_date else None
            ),
            "status": item.status,
            "created_at": (
                item.created_at.isoformat()
                if item.created_at else None
            ),
        })

    for blocker in blockers:
        intelligence_by_meeting[
            blocker.meeting_note_id
        ]["blockers"].append({
            "blocker": blocker.blocker,
            "severity": blocker.severity,
            "status": blocker.status,
            "created_at": (
                blocker.created_at.isoformat()
                if blocker.created_at else None
            ),
        })

    for risk in risks:
        intelligence_by_meeting[
            risk.meeting_note_id
        ]["risks"].append({
            "risk": risk.risk,
            "severity": risk.severity,
            "status": risk.status,
            "created_at": (
                risk.created_at.isoformat()
                if risk.created_at else None
            ),
        })

    # 5. Combine meeting notes and their intelligence.
    meetings = []

    for note in meeting_notes:
        meetings.append({
            "meeting_note_id": note.id,
            "title": note.title,
            "summary": note.summary,
            "created_at": (
                note.created_at.isoformat()
                if note.created_at else None
            ),
            **intelligence_by_meeting[note.id],
        })

    return {
        "project_id": project.id,
        "project_name": project.name,
        "total_meetings": len(meetings),
        "meetings": meetings,
    }
