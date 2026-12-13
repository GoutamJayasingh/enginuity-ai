
from datetime import date, datetime
from typing import Any


# ---------------------------------------------------------
# Risk configuration
# ---------------------------------------------------------

DIMENSION_WEIGHTS = {
    "sprint": 25,
    "bug": 25,
    "meeting": 20,
    "planning": 20,
    "github_activity": 10,
}

RISK_THRESHOLDS = {
    "low": 24,
    "moderate": 49,
    "high": 74,
}


# ---------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------

def normalize(value: Any) -> str:
    """Normalize strings for safe comparisons."""
    return str(value or "").strip().lower().replace("_", " ")


def as_date(value: Any) -> date | None:
    """Convert supported date values into date objects."""
    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    if isinstance(value, str):
        try:
            return datetime.fromisoformat(
                value.replace("Z", "+00:00")
            ).date()
        except ValueError:
            return None

    return None


def distribution_count(distribution: dict, accepted: set) -> int:
    """Count entries matching a set of normalized categories."""
    return sum(
        int(count or 0)
        for key, count in distribution.items()
        if normalize(key) in accepted
    )


def classify_risk(score: int) -> str:
    if score <= RISK_THRESHOLDS["low"]:
        return "Low"

    if score <= RISK_THRESHOLDS["moderate"]:
        return "Moderate"

    if score <= RISK_THRESHOLDS["high"]:
        return "High"

    return "Critical"


def build_dimension(
    points: int,
    available_points: int,
    evidence: dict,
) -> dict:
    """
    Normalize a dimension against only its available indicators.

    Missing indicators are excluded instead of being treated as zero.
    """
    if available_points == 0:
        return {
            "score": None,
            "available": False,
            "evidence": evidence,
        }

    score = round(
        (points / available_points) * 100
    )

    return {
        "score": score,
        "available": True,
        "earned_points": points,
        "available_points": available_points,
        "evidence": evidence,
    }


def completed_status(status: Any) -> bool:
    return normalize(status) in {
        "completed",
        "complete",
        "done",
        "closed",
    }


def active_status(status: Any) -> bool:
    return normalize(status) in {
        "open",
        "pending",
        "in progress",
        "inprogress",
        "todo",
        "to do",
    }


# ---------------------------------------------------------
# 1. Sprint Risk
# ---------------------------------------------------------


def calculate_sprint_risk(
    planning_data: dict,
    today: date,
) -> dict:

    sprints = planning_data.get("sprints")

    if not isinstance(sprints, list):
        return build_dimension(0, 0, {
            "message": "Sprint data unavailable."
        })

    unfinished_issues = planning_data.get("unfinished_issues")

    if not isinstance(unfinished_issues, list):
        return build_dimension(0, 0, {
            "message": "Unfinished issue details unavailable."
        })

    active_sprints = [
        sprint
        for sprint in sprints
        if normalize(sprint.get("status")) == "active"
    ]

    if not active_sprints:
        return build_dimension(0, 0, {
            "message": "No active sprint data available for sprint risk assessment."
        })

    active_sprint_ids = {
        sprint.get("id")
        for sprint in active_sprints
        if sprint.get("id") is not None
    }

    # Only count unfinished issues belonging to active sprints.
    active_unfinished_issues = [
        issue
        for issue in unfinished_issues
        if issue.get("sprint_id") in active_sprint_ids
    ]

    unfinished_count = len(active_unfinished_issues)

    high_priority_unfinished = sum(
        1
        for issue in active_unfinished_issues
        if normalize(issue.get("priority")) == "high"
    )

    expired_active_sprints = [
        sprint
        for sprint in active_sprints
        if (
            as_date(sprint.get("end_date")) is not None
            and as_date(sprint.get("end_date")) < today
        )
    ]

    # Verify that every active sprint has a valid issue count.
    has_complete_issue_counts = all(
        type(sprint.get("total_issues")) is int
        and sprint.get("total_issues") >= 0
        for sprint in active_sprints
    )

    # Calculate the total only when all active sprint counts are valid.
    active_total_issues = (
        sum(sprint["total_issues"] for sprint in active_sprints)
        if has_complete_issue_counts
        else 0
    )

    # Unfinished issue scoring: maximum 20.
    if unfinished_count == 0:
        unfinished_points = 0
    elif unfinished_count == 1:
        unfinished_points = 5
    elif unfinished_count <= 3:
        unfinished_points = 12
    else:
        unfinished_points = 20

    # High-priority unfinished issues: maximum 20.
    if high_priority_unfinished == 0:
        high_priority_points = 0
    elif high_priority_unfinished == 1:
        high_priority_points = 10
    else:
        high_priority_points = 20

    # Expired active sprint: maximum 25.
    expired_points = (
        25 if expired_active_sprints else 0
    )

    # Work concentration: maximum 20.
    concentration_points = 0

    if active_total_issues > 0:
        open_ratio = unfinished_count / active_total_issues

        if open_ratio >= 0.75:
            concentration_points = 20
        elif open_ratio >= 0.50:
            concentration_points = 12
        elif open_ratio >= 0.25:
            concentration_points = 5

    # Multiple active sprints: maximum 15.
    if len(active_sprints) <= 1:
        multiple_active_points = 0
    elif len(active_sprints) == 2:
        multiple_active_points = 8
    else:
        multiple_active_points = 15

    evidence = {
        "unfinished_issues_in_active_sprints": unfinished_count,
        "high_priority_unfinished_issues": high_priority_unfinished,
        "expired_active_sprints": len(expired_active_sprints),
        "active_sprint_total_issues": active_total_issues,
        "active_sprints": len(active_sprints),
    }

    return build_dimension(
        points=(
            unfinished_points
            + high_priority_points
            + expired_points
            + concentration_points
            + multiple_active_points
        ),
        available_points=(
            100 if has_complete_issue_counts and active_total_issues > 0
            else 80
        ),
        evidence={
            **evidence,
            "work_concentration_assessable": (
                has_complete_issue_counts and active_total_issues > 0
            ),
        },
    )

# ---------------------------------------------------------
# 2. Bug Risk
# ---------------------------------------------------------


def calculate_bug_risk(bug_data: dict) -> dict:

    total_issues = bug_data.get("total_project_issues")
    total_bugs = bug_data.get("total_bugs")
    bugs = bug_data.get("bugs")

    # Validate count types and values.
    if (
        type(total_issues) is not int
        or total_issues < 0
        or type(total_bugs) is not int
        or total_bugs < 0
        or not isinstance(bugs, list)
        or not all(isinstance(bug, dict) for bug in bugs)
    ):
        return build_dimension(0, 0, {
            "message": "Complete project bug analytics unavailable."
        })

    # Validate consistency between analytics and bug records.
    if (
        total_bugs != len(bugs)
        or total_bugs > total_issues
    ):
        return build_dimension(0, 0, {
            "message": "Inconsistent project bug analytics."
        })

    open_bugs = [
        bug for bug in bugs
        if active_status(bug.get("status"))
    ]

    high_priority_bugs = [
        bug for bug in open_bugs
        if normalize(bug.get("priority")) == "high"
    ]

    critical_bugs = [
        bug for bug in open_bugs
        if normalize(bug.get("priority")) == "critical"
    ]

    # Open bugs: maximum 30
    open_count = len(open_bugs)

    if open_count == 0:
        open_points = 0
    elif open_count == 1:
        open_points = 10
    elif open_count <= 3:
        open_points = 20
    else:
        open_points = 30

    # High-priority open bugs: maximum 25
    high_count = len(high_priority_bugs)

    if high_count == 0:
        high_points = 0
    elif high_count == 1:
        high_points = 15
    else:
        high_points = 25

    # Critical open bugs: maximum 25
    critical_count = len(critical_bugs)

    critical_points = (
        25 if critical_count > 0 else 0
    )

    # Bug concentration: maximum 20
    concentration_points = 0
    bug_percentage = None

    if total_issues > 0:
        bug_percentage = (
            total_bugs / total_issues
        ) * 100

        if bug_percentage >= 75:
            concentration_points = 20
        elif bug_percentage >= 50:
            concentration_points = 15
        elif bug_percentage >= 25:
            concentration_points = 10
        elif bug_percentage >= 10:
            concentration_points = 5

    evidence = {
        "total_project_issues": total_issues,
        "total_bugs": total_bugs,
        "validated_bug_records": len(bugs),
        "open_bugs": open_count,
        "high_priority_open_bugs": high_count,
        "critical_open_bugs": critical_count,
        "bug_percentage": bug_percentage,
    }

    available_points = 80 if total_issues == 0 else 100

    return build_dimension(
        points=(
            open_points
            + high_points
            + critical_points
            + concentration_points
        ),
        available_points=available_points,
        evidence=evidence,
    )

# ---------------------------------------------------------
# 3. Meeting Risk
# ---------------------------------------------------------


def calculate_meeting_risk(meeting_data: dict) -> dict:

    analytics = meeting_data.get("analytics")

    if not isinstance(analytics, dict):
        return build_dimension(0, 0, {
            "message": "Meeting analytics unavailable."
        })

    required_distribution_fields = [
        "blocker_status_distribution",
        "blocker_severity_distribution",
        "risk_status_distribution",
        "risk_severity_distribution",
    ]

    required_list_fields = [
        "overdue_action_items",
        "unassigned_action_items",
        "repeated_blockers",
        "repeated_risks",
    ]

    # Validate distribution structures and their counts.
    for field in required_distribution_fields:
        distribution = analytics.get(field)

        if (
            not isinstance(distribution, dict)
            or any(
                not isinstance(key, str)
                or type(count) is not int
                or count < 0
                for key, count in distribution.items()
            )
        ):
            return build_dimension(0, 0, {
                "message": f"Invalid meeting analytics: {field}."
            })

    # Validate action-item and repeated-concern lists.
    for field in required_list_fields:
        if not isinstance(analytics.get(field), list):
            return build_dimension(0, 0, {
                "message": f"Invalid meeting analytics: {field}."
            })

    # Meeting details are necessary to calculate blocker and risk counts.
    meetings = meeting_data.get("meetings")

    if not isinstance(meetings, list):
        return build_dimension(0, 0, {
            "message": "Meeting details unavailable."
        })

    # Validate nested meeting, blocker and risk records.
    for meeting in meetings:
        if not isinstance(meeting, dict):
            return build_dimension(0, 0, {
                "message": "Invalid meeting record."
            })

        for field in ("blockers", "risks"):
            records = meeting.get(field)

            if (
                not isinstance(records, list)
                or not all(
                    isinstance(record, dict)
                    for record in records
                )
            ):
                return build_dimension(0, 0, {
                    "message": f"Invalid meeting {field} data."
                })

    blockers = [
        blocker
        for meeting in meetings
        for blocker in meeting["blockers"]
    ]

    risks = [
        risk
        for meeting in meetings
        for risk in meeting["risks"]
    ]

    open_blockers = [
        blocker for blocker in blockers
        if active_status(blocker.get("status"))
    ]

    open_risks = [
        risk for risk in risks
        if active_status(risk.get("status"))
    ]

    high_blockers = [
        blocker for blocker in open_blockers
        if normalize(blocker.get("severity")) == "high"
    ]

    high_risks = [
        risk for risk in open_risks
        if normalize(risk.get("severity")) == "high"
    ]

    # Open blockers: maximum 20
    blocker_count = len(open_blockers)

    if blocker_count == 0:
        blocker_points = 0
    elif blocker_count == 1:
        blocker_points = 5
    elif blocker_count <= 3:
        blocker_points = 12
    else:
        blocker_points = 20

    # High-severity blockers: maximum 15
    if len(high_blockers) == 0:
        high_blocker_points = 0
    elif len(high_blockers) == 1:
        high_blocker_points = 8
    else:
        high_blocker_points = 15

    # Open risks: maximum 15
    risk_count = len(open_risks)

    if risk_count == 0:
        risk_points = 0
    elif risk_count == 1:
        risk_points = 5
    elif risk_count <= 3:
        risk_points = 10
    else:
        risk_points = 15

    # High-severity risks: maximum 10
    if len(high_risks) == 0:
        high_risk_points = 0
    elif len(high_risks) == 1:
        high_risk_points = 5
    else:
        high_risk_points = 10

    # Overdue actions: maximum 25
    overdue_count = len(analytics["overdue_action_items"])

    if overdue_count == 0:
        overdue_points = 0
    elif overdue_count == 1:
        overdue_points = 10
    elif overdue_count <= 3:
        overdue_points = 20
    else:
        overdue_points = 25

    # Unassigned actions: maximum 5
    unassigned_count = len(
        analytics["unassigned_action_items"]
    )

    if unassigned_count == 0:
        unassigned_points = 0
    elif unassigned_count == 1:
        unassigned_points = 3
    else:
        unassigned_points = 5

    # Repeated concerns: maximum 10
    repeated_blockers = len(
        analytics["repeated_blockers"]
    )

    repeated_risks = len(
        analytics["repeated_risks"]
    )

    repeated_points = (
        (5 if repeated_blockers > 0 else 0)
        + (5 if repeated_risks > 0 else 0)
    )

    evidence = {
        "open_blockers": blocker_count,
        "high_severity_open_blockers": len(high_blockers),
        "open_risks": risk_count,
        "high_severity_open_risks": len(high_risks),
        "overdue_actions": overdue_count,
        "unassigned_actions": unassigned_count,
        "repeated_blockers": repeated_blockers,
        "repeated_risks": repeated_risks,
    }

    return build_dimension(
        points=(
            blocker_points
            + high_blocker_points
            + risk_points
            + high_risk_points
            + overdue_points
            + unassigned_points
            + repeated_points
        ),
        available_points=100,
        evidence=evidence,
    )


# ---------------------------------------------------------
# 4. Planning Risk
# ---------------------------------------------------------

def calculate_planning_risk(
    planning_data: dict,
    today: date,
) -> dict:

    sprints = planning_data.get("sprints")
    warnings = planning_data.get("date_consistency_warnings")

    if not isinstance(sprints, list) or not isinstance(warnings, list):
        return build_dimension(0, 0, {
            "message": "Planning date analytics unavailable."
        })

    if not sprints:
        return build_dimension(0, 0, {
            "message": "No sprint schedule data available for planning risk assessment."
        })

    # Count each distinct overlapping sprint pair once.
    overlap_pairs = set()

    for warning in warnings:
        if normalize(warning.get("type")) == "overlapping sprints":
            ids = warning.get("sprint_ids", [])

            if len(ids) == 2:
                overlap_pairs.add(tuple(sorted(ids)))

    overlap_count = len(overlap_pairs)

    if overlap_count == 0:
        overlap_points = 0
    elif overlap_count == 1:
        overlap_points = 20
    else:
        overlap_points = 35

    # Only expired planned sprints count here.
    expired_planned = [
        sprint
        for sprint in sprints
        if (
            normalize(sprint.get("status")) == "planned"
            and as_date(sprint.get("end_date")) is not None
            and as_date(sprint.get("end_date")) < today
        )
    ]

    expired_count = len(expired_planned)

    if expired_count == 0:
        expired_points = 0
    elif expired_count == 1:
        expired_points = 15
    else:
        expired_points = 30

    invalid_count = sum(
        1
        for sprint in sprints
        if (
            as_date(sprint.get("start_date")) is not None
            and as_date(sprint.get("end_date")) is not None
            and as_date(sprint.get("start_date"))
            > as_date(sprint.get("end_date"))
        )
    )

    if invalid_count == 0:
        invalid_points = 0
    elif invalid_count == 1:
        invalid_points = 10
    else:
        invalid_points = 20

    missing_count = sum(
        1
        for sprint in sprints
        if (
            as_date(sprint.get("start_date")) is None
            or as_date(sprint.get("end_date")) is None
        )
    )

    if missing_count == 0:
        missing_points = 0
    elif missing_count == 1:
        missing_points = 8
    else:
        missing_points = 15

    evidence = {
        "overlapping_sprint_pairs": overlap_count,
        "expired_planned_sprints": expired_count,
        "invalid_date_ranges": invalid_count,
        "missing_sprint_dates": missing_count,
    }

    return build_dimension(
        points=(
            overlap_points
            + expired_points
            + invalid_points
            + missing_points
        ),
        available_points=100,
        evidence=evidence,
    )


# ---------------------------------------------------------
# 5. GitHub Activity Risk
# ---------------------------------------------------------


def calculate_github_activity_risk(
    github_data: dict,
    today: date,
) -> dict:

    repositories = github_data.get("repositories")

    if (
        not isinstance(repositories, list)
        or not repositories
        or not all(isinstance(repo, dict) for repo in repositories)
    ):
        return build_dimension(0, 0, {
            "message": "No valid connected repository data available."
        })

    # Check whether commit and PR data are explicitly available
    # for every connected repository.
    commit_data_available = all(
        "commits" in repository
        and isinstance(repository["commits"], list)
        for repository in repositories
    )

    pull_requests_data_available = all(
        "pull_requests" in repository
        and isinstance(repository["pull_requests"], list)
        for repository in repositories
    )

    commits = [
        commit
        for repository in repositories
        if isinstance(repository.get("commits"), list)
        for commit in repository["commits"]
        if isinstance(commit, dict)
    ]

    pull_requests = [
        pr
        for repository in repositories
        if isinstance(repository.get("pull_requests"), list)
        for pr in repository["pull_requests"]
        if isinstance(pr, dict)
    ]

    commit_dates = [
        as_date(commit.get("committed_at"))
        for commit in commits
    ]

    future_commit_dates = [
        value for value in commit_dates
        if value is not None and value > today
    ]

    valid_commit_dates = [
        value for value in commit_dates
        if value is not None and value <= today
    ]

    # Commit inactivity: maximum 50
    commit_points = 0
    inactivity_days = None

    commit_indicator_available = (
        commit_data_available and bool(valid_commit_dates)
    )

    if commit_indicator_available:
        latest_commit = max(valid_commit_dates)
        inactivity_days = (today - latest_commit).days

        if inactivity_days > 60:
            commit_points = 50
        elif inactivity_days > 30:
            commit_points = 35
        elif inactivity_days > 14:
            commit_points = 20
        elif inactivity_days > 7:
            commit_points = 10

    # Stale open PRs: maximum 30
    stale_prs = []

    if pull_requests_data_available:
        for pr in pull_requests:
            if normalize(pr.get("state")) != "open":
                continue

            updated_date = as_date(pr.get("updated_at"))

            if updated_date is not None:
                if (today - updated_date).days > 14:
                    stale_prs.append(pr)

    stale_count = len(stale_prs)

    if stale_count == 0:
        stale_points = 0
    elif stale_count == 1:
        stale_points = 10
    elif stale_count <= 3:
        stale_points = 20
    else:
        stale_points = 30

    # Unmerged closed PRs: maximum 20
    unmerged_closed = [
        pr
        for pr in pull_requests
        if (
            normalize(pr.get("state")) == "closed"
            and not pr.get("merged", False)
        )
    ] if pull_requests_data_available else []

    unmerged_count = len(unmerged_closed)

    if unmerged_count == 0:
        unmerged_points = 0
    elif unmerged_count == 1:
        unmerged_points = 10
    else:
        unmerged_points = 20

    # Normalize only against indicators with sufficient data.
    available_points = (
        (50 if commit_indicator_available else 0)
        + (50 if pull_requests_data_available else 0)
    )

    evidence = {
        "repository_count": len(repositories),
        "recorded_commit_count": len(commits),
        "commit_data_available": commit_data_available,
        "commit_indicator_available": commit_indicator_available,
        "pull_requests_data_available": pull_requests_data_available,
        "future_dated_commit_count": len(future_commit_dates),
        "latest_recorded_commit": (
            max(valid_commit_dates).isoformat()
            if valid_commit_dates else None
        ),
        "commit_inactivity_days": inactivity_days,
        "stale_open_pull_requests": stale_count,
        "unmerged_closed_pull_requests": unmerged_count,
    }

    return build_dimension(
        points=(
            commit_points
            + stale_points
            + unmerged_points
        ),
        available_points=available_points,
        evidence=evidence,
    )

# ---------------------------------------------------------
# Overall Risk Assessment
# ---------------------------------------------------------


def calculate_overall_risk(
    bug_data: dict,
    meeting_data: dict,
    planning_data: dict,
    github_data: dict,
    today: date | None = None,
) -> dict:
    """
    Calculate deterministic engineering risk scores.

    Missing dimensions are excluded from the weighted score.
    Data coverage is reported separately.
    """

    assessment_date = today or date.today()

    dimensions = {
        "sprint": calculate_sprint_risk(
            planning_data,
            assessment_date,
        ),
        "bug": calculate_bug_risk(bug_data),
        "meeting": calculate_meeting_risk(meeting_data),
        "planning": calculate_planning_risk(
            planning_data,
            assessment_date,
        ),
        "github_activity": calculate_github_activity_risk(
            github_data,
            assessment_date,
        ),
    }

    weighted_total = 0
    available_weight = 0

    for name, result in dimensions.items():
        if result["available"]:
            weight = DIMENSION_WEIGHTS[name]
            weighted_total += result["score"] * weight
            available_weight += weight

    if available_weight == 0:
        overall_score = None
        risk_level = "Unavailable"
    else:
        overall_score = round(
            weighted_total / available_weight
        )
        risk_level = classify_risk(overall_score)

    coverage = round(
        (available_weight / sum(DIMENSION_WEIGHTS.values()))
        * 100
    )

    return {
        "assessment_date": assessment_date.isoformat(),
        "overall_score": overall_score,
        "risk_level": risk_level,
        "data_coverage": coverage,
        "available_weight": available_weight,
        "dimension_scores": dimensions,
    }

