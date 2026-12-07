
from collections import Counter

from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.sprint import Sprint
from app.models.issue import Issue

from datetime import date

def analyze_project_sprints(
    db: Session,
    project_id: int,
    authenticated_user_id: int,
) -> dict:
    """
    Retrieve and analyze sprint and issue information
    for a project owned by the authenticated user.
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

    # 2. Retrieve all sprints belonging to the project
    sprints = (
        db.query(Sprint)
        .filter(Sprint.project_id == project_id)
        .order_by(Sprint.start_date)
        .all()
    )

    sprint_ids = [sprint.id for sprint in sprints]

    # 3. Retrieve issues belonging to these sprints
    issues = []

    if sprint_ids:
        issues = (
            db.query(Issue)
            .filter(Issue.sprint_id.in_(sprint_ids))
            .all()
        )

    # 4. Group issues by sprint
    issues_by_sprint = {}

    for issue in issues:
        issues_by_sprint.setdefault(
            issue.sprint_id, []
        ).append(issue)

    # 5. Analyze sprint date consistency
    date_consistency_warnings = (
        analyze_sprint_date_consistency(sprints)
    )

    # 5. Calculate sprint-level statistics
    sprint_analyses = []

    for sprint in sprints:
        sprint_issues = issues_by_sprint.get(
            sprint.id, []
        )

        status_distribution = Counter(
            (issue.status or "Unspecified")
            for issue in sprint_issues
        )

        priority_distribution = Counter(
            (issue.priority or "Unspecified")
            for issue in sprint_issues
        )

        issue_type_distribution = Counter(
            (issue.issue_type or "Unspecified")
            for issue in sprint_issues
        )

        sprint_analyses.append({
            "sprint_id": sprint.id,
            "sprint_name": sprint.name,
            "goal": sprint.goal,
            "start_date": (
                sprint.start_date.isoformat()
                if sprint.start_date else None
            ),
            "end_date": (
                sprint.end_date.isoformat()
                if sprint.end_date else None
            ),
            "status": sprint.status,
            "total_issues": len(sprint_issues),
            "status_distribution": dict(status_distribution),
            "priority_distribution": dict(priority_distribution),
            "issue_type_distribution": dict(issue_type_distribution),
        })

    # 6. Return structured analysis
    return {
        "project_id": project.id,
        "project_name": project.name,
        "total_sprints": len(sprints),
        "total_issues": len(issues),
        "date_consistency_warnings": date_consistency_warnings,
        "sprints": sprint_analyses,
    }


def analyze_sprint_date_consistency(sprints: list) -> list[dict]:
    """
    Detect sprint date and status inconsistencies.
    """

    today = date.today()
    warnings = []

    # Check individual sprint date and status consistency
    for sprint in sprints:

        if sprint.start_date > sprint.end_date:
            warnings.append({
                "type": "invalid_date_range",
                "sprint_id": sprint.id,
                "message": (
                    f"{sprint.name} has a start date "
                    "later than its end date."
                ),
            })

        status = (sprint.status or "").strip().lower()

        if (
            status in {"active", "planned"}
            and sprint.end_date < today
        ):
            warnings.append({
                "type": "expired_sprint_status",
                "sprint_id": sprint.id,
                "message": (
                    f"{sprint.name} has an end date in the past "
                    f"but its status is '{sprint.status}'."
                ),
            })

    # Check overlapping sprint date ranges
    for index, sprint_a in enumerate(sprints):

        for sprint_b in sprints[index + 1:]:

            if (
                sprint_a.start_date <= sprint_b.end_date
                and sprint_b.start_date <= sprint_a.end_date
            ):
                warnings.append({
                    "type": "overlapping_sprints",
                    "sprint_ids": [
                        sprint_a.id,
                        sprint_b.id,
                    ],
                    "message": (
                        f"{sprint_a.name} and {sprint_b.name} "
                        "have overlapping date ranges."
                    ),
                })

    return warnings

