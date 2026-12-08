
from datetime import date
from collections import Counter

import app.db.base_imports

from app.db.session import SessionLocal
from app.models.project import Project
from app.agents.meeting_agent_service import analyze_project_meetings


db = SessionLocal()

try:
    project = (
        db.query(Project)
        .order_by(Project.id)
        .first()
    )

    assert project is not None, "No project found."

    result = analyze_project_meetings(
        db=db,
        project_id=project.id,
        authenticated_user_id=project.owner_id,
    )

    analytics = result["analytics"]
    meetings = result["meetings"]

    # 1. Verify chronological ordering.
    timeline = analytics["meeting_timeline"]

    timeline_dates = [
        item["created_at"] or ""
        for item in timeline
    ]

    assert timeline_dates == sorted(timeline_dates)

    print("Meeting chronology: PASSED")

    # 2. Independently verify action-item classifications.
    expected_overdue = []
    expected_completed = []
    expected_unclear = []
    expected_unassigned = []

    today = date.today()

    completed_statuses = {
        "completed", "complete", "done", "closed"
    }

    active_statuses = {
        "pending", "in_progress", "in progress",
        "open", "todo", "to do"
    }

    for meeting in meetings:
        for item in meeting["action_items"]:

            status = (item["status"] or "").strip().lower()
            due_date_value = item["due_date"]

            if not item["assignee"] or not item["assignee"].strip():
                expected_unassigned.append(item)

            if not due_date_value:
                continue

            due_date = date.fromisoformat(due_date_value[:10])

            if due_date >= today:
                continue

            if status in completed_statuses:
                expected_completed.append(item)
            elif status in active_statuses:
                expected_overdue.append(item)
            else:
                expected_unclear.append(item)

    assert len(analytics["overdue_action_items"]) == len(expected_overdue)
    assert len(analytics["past_due_completed_items"]) == len(expected_completed)
    assert len(analytics["past_due_unclear_items"]) == len(expected_unclear)
    assert len(analytics["unassigned_action_items"]) == len(expected_unassigned)

    print("Action-item follow-up classification: PASSED")
    print("Unassigned action-item detection: PASSED")

    
    # 3. Verify repeated blocker and risk detection
    # across distinct meetings.
    for category, result_key, text_key in [
        ("blockers", "repeated_blockers", "blocker"),
        ("risks", "repeated_risks", "risk"),
    ]:
        occurrences = {}

        for meeting in meetings:
            for item in meeting[category]:
                normalized = " ".join(
                    (item[text_key] or "").strip().lower().split()
                )

                if not normalized:
                    continue

                if normalized not in occurrences:
                    occurrences[normalized] = set()

                occurrences[normalized].add(
                    meeting["meeting_note_id"]
                )

        expected_repeated = {
            text
            for text, meeting_ids in occurrences.items()
            if len(meeting_ids) >= 2
        }

        actual_repeated = {
            " ".join(
                item["description"].strip().lower().split()
            )
            for item in analytics[result_key]
        }

        assert actual_repeated == expected_repeated

    print("Repeated blocker detection: PASSED")
    print("Repeated risk detection: PASSED")


    print("Repeated blocker detection: PASSED")
    print("Repeated risk detection: PASSED")

    # 4. Verify unauthorized access.
    try:
        analyze_project_meetings(
            db=db,
            project_id=project.id,
            authenticated_user_id=-1,
        )
        raise AssertionError("Unauthorized access was not rejected.")

    except PermissionError:
        print("Ownership protection: PASSED")

    print("\nAll Meeting Agent follow-up tests passed.")

    print("\nFollow-up summary:")
    print("Overdue:", len(analytics["overdue_action_items"]))
    print("Past due but completed:", len(analytics["past_due_completed_items"]))
    print("Past due with unclear status:", len(analytics["past_due_unclear_items"]))
    print("Unassigned:", len(analytics["unassigned_action_items"]))
    print("Repeated blockers:", len(analytics["repeated_blockers"]))
    print("Repeated risks:", len(analytics["repeated_risks"]))

finally:
    db.close()
