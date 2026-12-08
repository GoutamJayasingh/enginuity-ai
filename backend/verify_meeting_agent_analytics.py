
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

    # Independently collect records from meeting data.
    decisions = [
        item for meeting in meetings
        for item in meeting["decisions"]
    ]

    action_items = [
        item for meeting in meetings
        for item in meeting["action_items"]
    ]

    blockers = [
        item for meeting in meetings
        for item in meeting["blockers"]
    ]

    risks = [
        item for meeting in meetings
        for item in meeting["risks"]
    ]

    # Verify total counts.
    assert analytics["total_decisions"] == len(decisions)
    assert analytics["total_action_items"] == len(action_items)
    assert analytics["total_blockers"] == len(blockers)
    assert analytics["total_risks"] == len(risks)

    print("Total intelligence counts: PASSED")

    # Verify action-item distributions.
    expected_statuses = Counter(
        item["status"] or "Unspecified"
        for item in action_items
    )

    expected_assignees = Counter(
        item["assignee"] or "Unassigned"
        for item in action_items
    )

    assert analytics["action_item_status_distribution"] == dict(expected_statuses)
    assert analytics["action_item_assignee_distribution"] == dict(expected_assignees)

    print("Action-item distributions: PASSED")

    # Verify due-date counts.
    with_due_date = sum(
        item["due_date"] is not None
        for item in action_items
    )

    assert analytics["action_items_with_due_date"] == with_due_date
    assert analytics["action_items_without_due_date"] == (
        len(action_items) - with_due_date
    )

    print("Action-item due-date counts: PASSED")

    # Verify blocker distributions.
    assert analytics["blocker_severity_distribution"] == dict(
        Counter(item["severity"] or "Unspecified" for item in blockers)
    )

    assert analytics["blocker_status_distribution"] == dict(
        Counter(item["status"] or "Unspecified" for item in blockers)
    )

    print("Blocker distributions: PASSED")

    # Verify risk distributions.
    assert analytics["risk_severity_distribution"] == dict(
        Counter(item["severity"] or "Unspecified" for item in risks)
    )

    assert analytics["risk_status_distribution"] == dict(
        Counter(item["status"] or "Unspecified" for item in risks)
    )

    print("Risk distributions: PASSED")

    # Verify meeting-wise counts.
    for meeting in meetings:
        counts = meeting["intelligence_counts"]

        assert counts["decisions"] == len(meeting["decisions"])
        assert counts["action_items"] == len(meeting["action_items"])
        assert counts["blockers"] == len(meeting["blockers"])
        assert counts["risks"] == len(meeting["risks"])

    print("Meeting-wise analytics: PASSED")

    # Verify unauthorized access.
    try:
        analyze_project_meetings(
            db=db,
            project_id=project.id,
            authenticated_user_id=-1,
        )
        raise AssertionError("Unauthorized access was not rejected.")

    except PermissionError:
        print("Ownership protection: PASSED")

    print("\nAll Meeting Agent analytics tests passed.")

    print("\nAnalytics summary:")
    print(analytics)

finally:
    db.close()
