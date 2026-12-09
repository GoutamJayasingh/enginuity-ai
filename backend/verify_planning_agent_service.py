
import app.db.base_imports

from fastapi import HTTPException

from app.db.session import SessionLocal
from app.models.project import Project

from app.agents.planning_agent_service import (
    analyze_project_planning,
)


db = SessionLocal()

try:
    # Find an existing project.
    project = db.query(Project).first()

    assert project is not None, "No project found in database."

    # Test 1: Authorized project access.
    result = analyze_project_planning(
        db=db,
        project_id=project.id,
        authenticated_user_id=project.owner_id,
    )

    assert result["project"]["id"] == project.id
    print("PASS: Authorized project access")

    # Test 2: Summary consistency.
    summary = result["summary"]

    assert (
        summary["total_issues"]
        == summary["completed_issues"]
        + summary["unfinished_issues"]
    )

    assert summary["total_sprints"] == len(result["sprints"])
    print("PASS: Summary statistics consistency")

    # Test 3: Issue classification.
    assert (
        len(result["completed_issues"])
        == summary["completed_issues"]
    )

    assert (
        len(result["unfinished_issues"])
        == summary["unfinished_issues"]
    )

    print("PASS: Completed and unfinished issue classification")

    # Test 4: Sprint-level statistics.
    for sprint in result["sprints"]:
        assert (
            sprint["total_issues"]
            == sprint["completed_issues"]
            + sprint["unfinished_issues"]
        )

    print("PASS: Sprint-level statistics")

    # Test 5: Unassigned issue limitation.
    assert result["unassigned_issues"] is None
    assert summary["unassigned_issues"] is None

    print("PASS: Unassigned issue limitation reported correctly")

    # Test 6: Unauthorized access.
    try:
        analyze_project_planning(
            db=db,
            project_id=project.id,
            authenticated_user_id=-1,
        )

        raise AssertionError(
            "Unauthorized project access was not rejected."
        )

    except HTTPException as exc:
        assert exc.status_code == 404

    print("PASS: Unauthorized project access rejected")

    print("\nAll Planning Agent data service tests passed.")

finally:
    db.close()
