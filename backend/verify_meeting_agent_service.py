
import app.db.base_imports

from app.db.session import SessionLocal
from app.models.project import Project
from app.agents.meeting_agent_service import analyze_project_meetings


db = SessionLocal()

try:
    # Find an existing project for testing.
    project = (
        db.query(Project)
        .order_by(Project.id)
        .first()
    )

    assert project is not None, "No project found for testing."

    # Test authorized retrieval.
    result = analyze_project_meetings(
        db=db,
        project_id=project.id,
        authenticated_user_id=project.owner_id,
    )

    assert result["project_id"] == project.id
    assert result["total_meetings"] == len(result["meetings"])

    for meeting in result["meetings"]:
        assert "decisions" in meeting
        assert "action_items" in meeting
        assert "blockers" in meeting
        assert "risks" in meeting

    print("Authorized retrieval: PASSED")
    print("Project:", result["project_name"])
    print("Total meetings:", result["total_meetings"])

    for meeting in result["meetings"]:
        print(
            meeting["title"],
            "| Decisions:", len(meeting["decisions"]),
            "| Action items:", len(meeting["action_items"]),
            "| Blockers:", len(meeting["blockers"]),
            "| Risks:", len(meeting["risks"]),
        )

    # Test unauthorized access.
    try:
        analyze_project_meetings(
            db=db,
            project_id=project.id,
            authenticated_user_id=-1,
        )
        raise AssertionError("Unauthorized access was not rejected.")

    except PermissionError:
        print("Unauthorized access protection: PASSED")

    print("\nAll Meeting Agent data service tests passed.")

finally:
    db.close()
