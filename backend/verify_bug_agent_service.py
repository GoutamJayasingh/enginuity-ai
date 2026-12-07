
import app.db.base_imports

from app.db.session import SessionLocal
from app.models.project import Project
from app.agents.bug_agent_service import analyze_project_bugs


db = SessionLocal()

try:
    # Retrieve an existing project and its owner
    project = db.query(Project).filter(
        Project.id == 1
    ).first()

    assert project is not None, "Test project not found."

    result = analyze_project_bugs(
        db=db,
        project_id=project.id,
        authenticated_user_id=project.owner_id,
    )

    # Test 1: Authorized project access
    assert result["project_id"] == project.id
    print("TEST 1 PASSED: Authorized project access")

    # Test 2: Issue classification
    assert result["total_project_issues"] == 1
    assert result["total_bugs"] == 0
    assert result["non_bug_issues"] == 1
    assert result["unclassified_issues"] == 0
    print("TEST 2 PASSED: Issue classification")

    # Test 3: Bug statistics
    assert result["bug_priority_distribution"] == {}
    assert result["bug_status_distribution"] == {}
    assert result["total_bugs"] == 0
    print("TEST 3 PASSED: Bug statistics")

    # Test 4: Sprint distribution
    assert len(result["sprint_wise_bug_distribution"]) == 2
    assert all(
        sprint["bug_count"] == 0
        for sprint in result["sprint_wise_bug_distribution"]
    )
    print("TEST 4 PASSED: Sprint-wise bug distribution")

    # Test 5: Unauthorized project access
    try:
        analyze_project_bugs(
            db=db,
            project_id=project.id,
            authenticated_user_id=-1,
        )
        raise AssertionError(
            "Unauthorized access was not rejected."
        )

    except PermissionError:
        print("TEST 5 PASSED: Unauthorized access rejected")

    print("\nALL BUG AGENT DATA SERVICE TESTS PASSED")

    print("\nANALYSIS SUMMARY:")
    print(result)

finally:
    db.close()
