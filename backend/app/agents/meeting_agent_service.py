
from collections import Counter
from datetime import date
import re

from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.meeting_note import MeetingNote
from app.models.meeting_decision import MeetingDecision
from app.models.meeting_action_item import MeetingActionItem
from app.models.meeting_blocker import MeetingBlocker
from app.models.meeting_risk import MeetingRisk


def normalize_intelligence_text(text: str) -> str:
    """
    Normalize text for exact wording comparisons.
    """
    return re.sub(r"\s+", " ", text.strip().lower())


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

    # 6. Calculate meeting-wise intelligence counts.
    for meeting in meetings:
        meeting["intelligence_counts"] = {
            "decisions": len(meeting["decisions"]),
            "action_items": len(meeting["action_items"]),
            "blockers": len(meeting["blockers"]),
            "risks": len(meeting["risks"]),
        }

    # 7. Calculate project-wide analytics.
    all_decisions = [
        decision
        for meeting in meetings
        for decision in meeting["decisions"]
    ]

    all_action_items = [
        item
        for meeting in meetings
        for item in meeting["action_items"]
    ]

    all_blockers = [
        blocker
        for meeting in meetings
        for blocker in meeting["blockers"]
    ]

    all_risks = [
        risk
        for meeting in meetings
        for risk in meeting["risks"]
    ]

    action_item_status_distribution = Counter(
        item["status"] or "Unspecified"
        for item in all_action_items
    )

    action_item_assignee_distribution = Counter(
        item["assignee"] or "Unassigned"
        for item in all_action_items
    )

    blocker_severity_distribution = Counter(
        blocker["severity"] or "Unspecified"
        for blocker in all_blockers
    )

    blocker_status_distribution = Counter(
        blocker["status"] or "Unspecified"
        for blocker in all_blockers
    )

    risk_severity_distribution = Counter(
        risk["severity"] or "Unspecified"
        for risk in all_risks
    )

    risk_status_distribution = Counter(
        risk["status"] or "Unspecified"
        for risk in all_risks
    )

    action_items_with_due_date = sum(
        1 for item in all_action_items
        if item["due_date"] is not None
    )

    action_items_without_due_date = (
        len(all_action_items) - action_items_with_due_date
    )

    analytics = {
        "total_decisions": len(all_decisions),
        "total_action_items": len(all_action_items),
        "total_blockers": len(all_blockers),
        "total_risks": len(all_risks),

        "action_item_status_distribution": dict(
            action_item_status_distribution
        ),
        "action_item_assignee_distribution": dict(
            action_item_assignee_distribution
        ),

        "action_items_with_due_date": action_items_with_due_date,
        "action_items_without_due_date": action_items_without_due_date,

        "blocker_severity_distribution": dict(
            blocker_severity_distribution
        ),
        "blocker_status_distribution": dict(
            blocker_status_distribution
        ),

        "risk_severity_distribution": dict(
            risk_severity_distribution
        ),
        "risk_status_distribution": dict(
            risk_status_distribution
        ),
    }

    # 8. Analyze meeting chronology.
    meeting_timeline = sorted(
        meetings,
        key=lambda meeting: meeting["created_at"] or "",
    )

    meeting_timeline = [
        {
            "meeting_note_id": meeting["meeting_note_id"],
            "title": meeting["title"],
            "created_at": meeting["created_at"],
        }
        for meeting in meeting_timeline
    ]

    # 9. Analyze action-item follow-ups.
    today = date.today()

    completed_statuses = {
        "completed",
        "complete",
        "done",
        "closed",
    }

    active_statuses = {
        "pending",
        "in_progress",
        "in progress",
        "open",
        "todo",
        "to do",
    }

    overdue_action_items = []
    past_due_completed_items = []
    past_due_unclear_items = []
    unassigned_action_items = []

    for meeting in meetings:
        for item in meeting["action_items"]:

            status = (
                item["status"] or ""
            ).strip().lower()

            due_date_value = item["due_date"]

            # Identify action items without assignees.
            if (
                not item["assignee"]
                or not item["assignee"].strip()
            ):
                unassigned_action_items.append({
                    "meeting_title": meeting["title"],
                    "action_item": item["action_item"],
                    "due_date": due_date_value,
                    "status": item["status"],
                })

            if not due_date_value:
                continue

            due_date = date.fromisoformat(
                due_date_value[:10]
            )

            if due_date >= today:
                continue

            action_item_details = {
                "meeting_title": meeting["title"],
                "action_item": item["action_item"],
                "assignee": item["assignee"],
                "due_date": due_date_value,
                "status": item["status"],
            }

            if status in completed_statuses:
                past_due_completed_items.append(
                    action_item_details
                )

            elif status in active_statuses:
                overdue_action_items.append(
                    action_item_details
                )

            else:
                past_due_unclear_items.append(
                    action_item_details
                )

    # 10. Identify repeated blockers and risks
    # across distinct meetings.
    def find_repeated_items(meetings, category):
        occurrences = {}

        for meeting in meetings:
            for item in meeting[category]:

                original_text = (
                    item["blocker"]
                    if category == "blockers"
                    else item["risk"]
                )

                normalized_text = normalize_intelligence_text(
                    original_text
                )

                if not normalized_text:
                    continue

                if normalized_text not in occurrences:
                    occurrences[normalized_text] = {
                        "description": original_text,
                        "meeting_titles": [],
                        "meeting_note_ids": set(),
                        "occurrences": 0,
                    }

                record = occurrences[normalized_text]

                record["occurrences"] += 1

                record["meeting_note_ids"].add(
                    meeting["meeting_note_id"]
                )

                if meeting["title"] not in record["meeting_titles"]:
                    record["meeting_titles"].append(
                        meeting["title"]
                    )

        repeated_items = []

        for item in occurrences.values():

            # A repeated item must appear in at least
            # two different meetings.
            if len(item["meeting_note_ids"]) < 2:
                continue

            repeated_items.append({
                "description": item["description"],
                "meeting_titles": item["meeting_titles"],
                "occurrences": item["occurrences"],
                "meeting_count": len(item["meeting_note_ids"]),
            })

        return repeated_items

    repeated_blockers = find_repeated_items(
        meetings,
        "blockers",
    )

    repeated_risks = find_repeated_items(
        meetings,
        "risks",
    )

    # 11. Add timeline and follow-up analysis to analytics.
    analytics.update({
        "meeting_timeline": meeting_timeline,
        "overdue_action_items": overdue_action_items,
        "past_due_completed_items": past_due_completed_items,
        "past_due_unclear_items": past_due_unclear_items,
        "unassigned_action_items": unassigned_action_items,
        "repeated_blockers": repeated_blockers,
        "repeated_risks": repeated_risks,
    })

    return {
        "project_id": project.id,
        "project_name": project.name,
        "total_meetings": len(meetings),
        "analytics": analytics,
        "meetings": meetings,
    }
