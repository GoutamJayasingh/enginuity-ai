
from collections import Counter

from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.sprint import Sprint
from app.models.issue import Issue


def analyze_project_bugs(
    db: Session,
    project_id: int,
    authenticated_user_id: int,
) -> dict:
    """
    Retrieve and analyze bug information for a project
    owned by the authenticated user.
    """

    # 1. Verify project ownership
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

    # 2. Retrieve project sprints
    sprints = (
        db.query(Sprint)
        .filter(Sprint.project_id == project_id)
        .order_by(Sprint.start_date)
        .all()
    )

    # 3. Retrieve issues belonging to those sprints
    issues = (
        db.query(Issue)
        .join(Sprint, Issue.sprint_id == Sprint.id)
        .filter(Sprint.project_id == project_id)
        .order_by(Issue.created_at)
        .all()
    )

    # 4. Classify issues using explicit issue_type values
    bugs = []
    non_bug_count = 0
    unclassified_count = 0

    for issue in issues:

        issue_type = (
            (issue.issue_type or "").strip().lower()
        )

        if issue_type == "bug":
            bugs.append(issue)

        elif not issue_type:
            unclassified_count += 1

        else:
            non_bug_count += 1

    # 5. Calculate bug distributions
    priority_distribution = Counter(
        bug.priority or "Unspecified"
        for bug in bugs
    )

    status_distribution = Counter(
        bug.status or "Unspecified"
        for bug in bugs
    )

    sprint_bug_counts = {
        sprint.id: {
            "sprint_name": sprint.name,
            "bug_count": 0,
        }
        for sprint in sprints
    }

    for bug in bugs:
        if bug.sprint_id in sprint_bug_counts:
            sprint_bug_counts[bug.sprint_id]["bug_count"] += 1

    # 6. Calculate monthly bug creation trends
    creation_trends = Counter(
        bug.created_at.strftime("%Y-%m")
        for bug in bugs
        if bug.created_at is not None
    )

    # 7. Prepare bug details
    bug_details = []

    for bug in bugs:
        bug_details.append({
            "issue_id": bug.id,
            "title": bug.title,
            "description": bug.description,
            "priority": bug.priority,
            "status": bug.status,
            "sprint_id": bug.sprint_id,
            "created_at": (
                bug.created_at.isoformat()
                if bug.created_at else None
            ),
        })

    # 8. Return structured analysis data
    return {
        "project_id": project.id,
        "project_name": project.name,
        "total_sprints": len(sprints),
        "total_project_issues": len(issues),
        "total_bugs": len(bugs),
        "non_bug_issues": non_bug_count,
        "unclassified_issues": unclassified_count,
        "bug_priority_distribution": dict(
            priority_distribution
        ),
        "bug_status_distribution": dict(
            status_distribution
        ),
        "sprint_wise_bug_distribution": list(
            sprint_bug_counts.values()
        ),
        "bug_creation_trends": dict(creation_trends),
        "bugs": bug_details,
    }
