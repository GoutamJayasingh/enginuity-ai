
from collections import Counter

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.project import Project
from app.models.sprint import Sprint
from app.models.issue import Issue

from datetime import date

COMPLETED_STATUSES = {
    "completed",
    "complete",
    "done",
    "closed",
}

def analyze_planning_date_consistency(
    sprints: list,
    today: date | None = None,
) -> list[dict]:
    """
    Detect sprint date and status inconsistencies
    for project planning.
    """

    today = today or date.today()
    warnings = []

    # 1. Check individual sprint date consistency.
    for sprint in sprints:

        start_date = sprint.start_date
        end_date = sprint.end_date

        if start_date is None or end_date is None:
            warnings.append({
                "type": "missing_sprint_dates",
                "sprint_id": sprint.id,
                "message": (
                    f"{sprint.name} has missing start or end dates."
                ),
            })
            continue

        if start_date > end_date:
            warnings.append({
                "type": "invalid_date_range",
                "sprint_id": sprint.id,
                "message": (
                    f"{sprint.name} has a start date "
                    "later than its end date."
                ),
            })
            continue

        status_value = (
            (sprint.status or "").strip().lower()
        )

        if (
            status_value in {"active", "planned"}
            and end_date < today
        ):
            warnings.append({
                "type": "expired_sprint_status",
                "sprint_id": sprint.id,
                "message": (
                    f"{sprint.name} has an end date in the past "
                    f"but its status is '{sprint.status}'."
                ),
            })

    # 2. Check overlapping sprint date ranges.
    for index, sprint_a in enumerate(sprints):

        if (
            sprint_a.start_date is None
            or sprint_a.end_date is None
            or sprint_a.start_date > sprint_a.end_date
        ):
            continue

        for sprint_b in sprints[index + 1:]:

            if (
                sprint_b.start_date is None
                or sprint_b.end_date is None
                or sprint_b.start_date > sprint_b.end_date
            ):
                continue

            if (
                sprint_a.start_date <= sprint_b.end_date
                and sprint_b.start_date <= sprint_a.end_date
            ):
                warnings.append({
                    "type": "overlapping_sprints",
                    "sprint_ids": [sprint_a.id, sprint_b.id],
                    "overlap_start_date": max(
                        sprint_a.start_date,
                        sprint_b.start_date,
                    ).isoformat(),
                    "overlap_end_date": min(
                        sprint_a.end_date,
                        sprint_b.end_date,
                    ).isoformat(),
                    "message": (
                        f"{sprint_a.name} and {sprint_b.name} overlap "
                        f"from {max(sprint_a.start_date, sprint_b.start_date)} "
                        f"to {min(sprint_a.end_date, sprint_b.end_date)}."
                    ),
                })

    return warnings


def analyze_project_planning(
    db: Session,
    project_id: int,
    authenticated_user_id: int,
):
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
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found.",
        )

    # 2. Retrieve all project sprints.
    sprints = (
        db.query(Sprint)
        .filter(Sprint.project_id == project_id)
        .order_by(Sprint.start_date.asc())
        .all()
    )

    # 2.1 Analyze sprint date consistency.
    date_consistency_warnings = (
        analyze_planning_date_consistency(sprints)
    )

    # 3. Retrieve issues assigned to sprints belonging to this project.
    issues = (
        db.query(Issue)
        .join(
            Sprint,
            Issue.sprint_id == Sprint.id,
        )
        .filter(Sprint.project_id == project_id)
        .order_by(Issue.created_at.asc())
        .all()
    )

    # 4. Separate completed and unfinished issues.
    completed_issues = []
    unfinished_issues = []

    for issue in issues:
        normalized_status = (
            (issue.status or "").strip().lower()
        )

        if normalized_status in COMPLETED_STATUSES:
            completed_issues.append(issue)
        else:
            unfinished_issues.append(issue)

    # 5. Calculate issue distributions.
    status_distribution = dict(
        Counter(
            (issue.status or "Unspecified")
            for issue in issues
        )
    )

    priority_distribution = dict(
        Counter(
            (issue.priority or "Unspecified")
            for issue in issues
        )
    )

    issue_type_distribution = dict(
        Counter(
            (issue.issue_type or "Unspecified")
            for issue in issues
        )
    )

    sprint_name_by_id = {
        sprint.id: sprint.name
        for sprint in sprints
    }

    # 6. Build structured issue information.
    def serialize_issue(issue):
        return {
            "id": issue.id,
            "title": issue.title,
            "description": issue.description,
            "issue_type": issue.issue_type,
            "priority": issue.priority,
            "status": issue.status,
            "created_at": issue.created_at.isoformat()
            if issue.created_at else None,
            "sprint_id": issue.sprint_id,
            "sprint_name": sprint_name_by_id.get(issue.sprint_id),
        }

    # 7. Calculate sprint-level statistics.
    sprint_analysis = []

    for sprint in sprints:
        sprint_issues = [
            issue
            for issue in issues
            if issue.sprint_id == sprint.id
        ]

        sprint_completed = [
            issue
            for issue in sprint_issues
            if (issue.status or "").strip().lower()
            in COMPLETED_STATUSES
        ]

        sprint_analysis.append({
            "id": sprint.id,
            "name": sprint.name,
            "goal": sprint.goal,
            "status": sprint.status,
            "start_date": (
                sprint.start_date.isoformat()
                if sprint.start_date else None
            ),
            "end_date": (
                sprint.end_date.isoformat()
                if sprint.end_date else None
            ),
            "total_issues": len(sprint_issues),
            "completed_issues": len(sprint_completed),
            "unfinished_issues": (
                len(sprint_issues) - len(sprint_completed)
            ),
            "issues": [
                serialize_issue(issue)
                for issue in sprint_issues
            ],
        })

    # 8. Return project planning context.
    return {
        "project": {
            "id": project.id,
            "name": project.name,
            "description": project.description,
            "status": project.status,
        },
        "summary": {
            "total_sprints": len(sprints),
            "total_issues": len(issues),
            "completed_issues": len(completed_issues),
            "unfinished_issues": len(unfinished_issues),
            "unassigned_issues": None,
        },
        "distributions": {
            "status": status_distribution,
            "priority": priority_distribution,
            "issue_type": issue_type_distribution,
        },
        "completed_issues": [
            serialize_issue(issue)
            for issue in completed_issues
        ],
        "unfinished_issues": [
            serialize_issue(issue)
            for issue in unfinished_issues
        ],
        "unassigned_issues": None,
        "sprints": sprint_analysis,
        "date_consistency_warnings": date_consistency_warnings,
        "planning_data_limitations": [
            "Issues without a sprint cannot currently be associated "
            "with a project because the Issue model has no project_id."
        ],
    }
