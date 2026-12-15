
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

    # Validate scoring inputs.
    if (
        type(points) is not int
        or type(available_points) is not int
        or points < 0
        or available_points < 0
        or points > 100
        or available_points > 100
        or points > available_points
        or not isinstance(evidence, dict)
    ):
        return {
            "score": None,
            "available": False,
            "evidence": {
                "message": "Invalid risk dimension scoring inputs."
            },
        }

    # No assessable indicators.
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

    if not isinstance(planning_data, dict):
        return build_dimension(0, 0, {
            "message": "Sprint analytics must be a valid dictionary."
        })

    sprints = planning_data.get("sprints")
    unfinished_issues = planning_data.get("unfinished_issues")

    if not isinstance(sprints, list) or not isinstance(unfinished_issues, list):
        return build_dimension(0, 0, {
            "message": "Sprint or unfinished issue data unavailable."
        })

    if not sprints:
        return build_dimension(0, 0, {
            "message": "No sprint data available."
        })

    # Validate sprint records and their identifiers.
    sprint_ids = set()

    for sprint in sprints:
        if not isinstance(sprint, dict):
            return build_dimension(0, 0, {
                "message": "Malformed sprint record."
            })

        sprint_id = sprint.get("id")
        sprint_status = sprint.get("status")

        if (
            type(sprint_id) is not int
            or sprint_id <= 0
            or sprint_id in sprint_ids
            or not isinstance(sprint_status, str)
            or not sprint_status.strip()
        ):
            return build_dimension(0, 0, {
                "message": "Invalid sprint identifier or status."
            })

        sprint_ids.add(sprint_id)

    # Validate unfinished issue records.
    for issue in unfinished_issues:
        if not isinstance(issue, dict):
            return build_dimension(0, 0, {
                "message": "Malformed unfinished issue record."
            })

        issue_sprint_id = issue.get("sprint_id")

        if (
            type(issue_sprint_id) is not int
            or issue_sprint_id not in sprint_ids
        ):
            return build_dimension(0, 0, {
                "message": "Invalid sprint reference in unfinished issue data."
            })

    # Identify active sprints.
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
        sprint["id"] for sprint in active_sprints
    }

    # Only consider unfinished issues belonging to active sprints.
    active_unfinished_issues = [
        issue
        for issue in unfinished_issues
        if issue["sprint_id"] in active_sprint_ids
    ]

    unfinished_count = len(active_unfinished_issues)

    # A priority indicator is assessable only when every active
    # unfinished issue has a non-empty string priority.
    recognized_priorities = {
        "low",
        "medium",
        "high",
        "critical",
    }

    priority_indicator_available = all(
        isinstance(issue.get("priority"), str)
        and normalize(issue.get("priority")) in recognized_priorities
        for issue in active_unfinished_issues
    )

    high_priority_unfinished = sum(
        1
        for issue in active_unfinished_issues
        if normalize(issue.get("priority")) in {
            "high",
            "critical",
        }
    )

    # Validate active sprint issue counts.
    has_complete_issue_counts = all(
        type(sprint.get("total_issues")) is int
        and sprint["total_issues"] >= 0
        for sprint in active_sprints
    )

    active_total_issues = (
        sum(sprint["total_issues"] for sprint in active_sprints)
        if has_complete_issue_counts
        else 0
    )

    # Check issue-count consistency separately for every active sprint.
    unfinished_counts_by_sprint = {
        sprint_id: sum(
            1
            for issue in active_unfinished_issues
            if issue["sprint_id"] == sprint_id
        )
        for sprint_id in active_sprint_ids
    }

    issue_count_consistent = (
        has_complete_issue_counts
        and all(
            unfinished_counts_by_sprint[sprint["id"]]
            <= sprint["total_issues"]
            for sprint in active_sprints
        )
    )

    concentration_assessable = (
        issue_count_consistent
        and active_total_issues > 0
    )

    # Validate whether expiry can be assessed for every active sprint.
    active_end_dates = []

    for sprint in active_sprints:
        try:
            parsed_end_date = as_date(sprint.get("end_date"))
        except (TypeError, ValueError, OverflowError):
            parsed_end_date = None

        active_end_dates.append(parsed_end_date)

    expiry_assessable = all(
        end_date is not None
        for end_date in active_end_dates
    )

    expired_active_sprints = (
        [
            sprint
            for sprint, end_date in zip(active_sprints, active_end_dates)
            if end_date < today
        ]
        if expiry_assessable
        else []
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
    if not priority_indicator_available:
        high_priority_points = 0
    elif high_priority_unfinished == 0:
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

    if concentration_assessable:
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

    # Exclude indicators whose source data is incomplete.
    available_points = (
        20
        + (20 if priority_indicator_available else 0)
        + 15
        + (25 if expiry_assessable else 0)
        + (20 if concentration_assessable else 0)
    )

    evidence = {
        "unfinished_issues_in_active_sprints": unfinished_count,
        "high_priority_unfinished_issues": high_priority_unfinished,
        "priority_indicator_available": priority_indicator_available,
        "unclassified_priority_issues": sum(
            1
            for issue in active_unfinished_issues
            if (
                not isinstance(issue.get("priority"), str)
                or not issue["priority"].strip()
            )
        ),
        "expired_active_sprints": len(expired_active_sprints),
        "active_sprint_total_issues": active_total_issues,
        "active_sprints": len(active_sprints),
        "expiry_assessable": expiry_assessable,
        "concentration_assessable": concentration_assessable,
        "work_concentration_assessable": concentration_assessable,
        "issue_count_consistent": issue_count_consistent,
    }

    return build_dimension(
        points=(
            unfinished_points
            + (high_priority_points if priority_indicator_available else 0)
            + expired_points
            + concentration_points
            + multiple_active_points
        ),
        available_points=available_points,
        evidence=evidence,
    )

# ---------------------------------------------------------
# 2. Bug Risk
# ---------------------------------------------------------




def calculate_bug_risk(bug_data: dict) -> dict:
    if not isinstance(bug_data, dict):
        return build_dimension(0, 0, {
            "message": "Bug analytics must be a valid dictionary."
        })

    total_issues = bug_data.get("total_project_issues")
    total_bugs = bug_data.get("total_bugs")
    bugs = bug_data.get("bugs")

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

    if (
        total_bugs != len(bugs)
        or total_bugs > total_issues
    ):
        return build_dimension(0, 0, {
            "message": "Inconsistent project bug analytics."
        })

    recognized_status = all(
        isinstance(bug.get("status"), str)
        and (
            active_status(bug.get("status"))
            or completed_status(bug.get("status"))
        )
        for bug in bugs
    )

    unclassified_status_count = sum(
        1
        for bug in bugs
        if not (
            isinstance(bug.get("status"), str)
            and (
                active_status(bug.get("status"))
                or completed_status(bug.get("status"))
            )
        )
    )

    open_bugs = (
        [
            bug for bug in bugs
            if active_status(bug.get("status"))
        ]
        if recognized_status
        else []
    )

    recognized_priorities = {
        "low",
        "medium",
        "high",
        "critical",
    }

    priority_indicator_available = (
        recognized_status
        and all(
            isinstance(bug.get("priority"), str)
            and normalize(bug.get("priority")) in recognized_priorities
            for bug in open_bugs
        )
    )

    unclassified_priority_count = sum(
        1
        for bug in open_bugs
        if (
            not isinstance(bug.get("priority"), str)
            or normalize(bug.get("priority")) not in recognized_priorities
        )
    )

    # Open bug count: maximum 30.
    open_count = len(open_bugs)

    if open_count == 0:
        open_points = 0
    elif open_count == 1:
        open_points = 10
    elif open_count <= 3:
        open_points = 20
    else:
        open_points = 30

    high_priority_bugs = (
        [
            bug for bug in open_bugs
            if normalize(bug.get("priority")) == "high"
        ]
        if priority_indicator_available
        else []
    )

    critical_bugs = (
        [
            bug for bug in open_bugs
            if normalize(bug.get("priority")) == "critical"
        ]
        if priority_indicator_available
        else []
    )

    # High-priority open bugs: maximum 25.
    high_count = len(high_priority_bugs)

    if high_count == 0:
        high_points = 0
    elif high_count == 1:
        high_points = 15
    else:
        high_points = 25

    # Critical open bugs: maximum 25.
    critical_count = len(critical_bugs)
    critical_points = 25 if critical_count > 0 else 0

    # Bug concentration: maximum 20.
    concentration_points = 0
    bug_percentage = None

    if total_issues > 0:
        bug_percentage = (total_bugs / total_issues) * 100

        if bug_percentage >= 75:
            concentration_points = 20
        elif bug_percentage >= 50:
            concentration_points = 15
        elif bug_percentage >= 25:
            concentration_points = 10
        elif bug_percentage >= 10:
            concentration_points = 5

    available_points = (
        (30 if recognized_status else 0)
        + (50 if priority_indicator_available else 0)
        + (20 if total_issues > 0 else 0)
    )

    evidence = {
        "total_project_issues": total_issues,
        "total_bugs": total_bugs,
        "validated_bug_records": len(bugs),
        "status_indicator_available": recognized_status,
        "unclassified_status_count": unclassified_status_count,
        "open_bugs": open_count if recognized_status else None,
        "priority_indicator_available": priority_indicator_available,
        "unclassified_priority_count": unclassified_priority_count,
        "high_priority_open_bugs": (
            high_count if priority_indicator_available else None
        ),
        "critical_open_bugs": (
            critical_count if priority_indicator_available else None
        ),
        "bug_percentage": bug_percentage,
    }

    points = (
        open_points
        + (high_points + critical_points
           if priority_indicator_available else 0)
        + concentration_points
    )

    return build_dimension(
        points=points,
        available_points=available_points,
        evidence=evidence,
    )

# ---------------------------------------------------------
# 3. Meeting Risk
# ---------------------------------------------------------



def calculate_meeting_risk(meeting_data: dict) -> dict:
    if not isinstance(meeting_data, dict):
        return build_dimension(0, 0, {
            "message": "Meeting data must be a valid dictionary."
        })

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

    for field in required_list_fields:
        if not isinstance(analytics.get(field), list):
            return build_dimension(0, 0, {
                "message": f"Invalid meeting analytics: {field}."
            })

    meetings = meeting_data.get("meetings")

    if not isinstance(meetings, list):
        return build_dimension(0, 0, {
            "message": "Meeting details unavailable."
        })

    # Validate nested meeting, blocker and risk records.
        # Validate nested meeting, action-item, blocker and risk records.
    for meeting in meetings:
        if not isinstance(meeting, dict):
            return build_dimension(0, 0, {
                "message": "Invalid meeting record."
            })

        action_items = meeting.get("action_items")
        blockers_data = meeting.get("blockers")
        risks_data = meeting.get("risks")

        if (
            not isinstance(action_items, list)
            or not all(isinstance(item, dict) for item in action_items)
        ):
            return build_dimension(0, 0, {
                "message": "Invalid meeting action-item data."
            })

        if (
            not isinstance(blockers_data, list)
            or not all(isinstance(record, dict) for record in blockers_data)
        ):
            return build_dimension(0, 0, {
                "message": "Invalid meeting blockers data."
            })

        if (
            not isinstance(risks_data, list)
            or not all(isinstance(record, dict) for record in risks_data)
        ):
            return build_dimension(0, 0, {
                "message": "Invalid meeting risks data."
            })

        for item in action_items:
            if (
                not isinstance(item.get("action_item"), str)
                or not item["action_item"].strip()
                or (
                    item.get("assignee") is not None
                    and not isinstance(item.get("assignee"), str)
                )
                or (
                    item.get("status") is not None
                    and not isinstance(item.get("status"), str)
                )
                or (
                    item.get("due_date") is not None
                    and (
                        not isinstance(item.get("due_date"), str)
                        or as_date(item["due_date"]) is None
                    )
                )
            ):
                return build_dimension(0, 0, {
                    "message": "Invalid meeting action-item record."
                })

    # Validate overdue and unassigned action summaries
    # against their original detailed records.
    action_summary_fields = {
        "overdue_action_items": (
            "meeting_title",
            "action_item",
            "status",
            "due_date",
            "assignee",
        ),
        "unassigned_action_items": (
            "meeting_title",
            "action_item",
            "status",
            "due_date",
        ),
    }

    for field, required_fields in action_summary_fields.items():
        summary_records = analytics[field]

        used_matches = set()

        for summary in summary_records:
            if not isinstance(summary, dict):
                return build_dimension(0, 0, {
                    "message": f"Invalid meeting analytics: {field}."
                })

            if any(key not in summary for key in required_fields):
                return build_dimension(0, 0, {
                    "message": f"Invalid meeting analytics: {field}."
                })

            if (
                not isinstance(summary["meeting_title"], str)
                or not summary["meeting_title"].strip()
                or not isinstance(summary["action_item"], str)
                or not summary["action_item"].strip()
                or not isinstance(summary["status"], str)
                or (
                    summary["due_date"] is not None
                    and (
                        not isinstance(summary["due_date"], str)
                        or as_date(summary["due_date"]) is None
                    )
                )
            ):
                return build_dimension(0, 0, {
                    "message": f"Invalid meeting analytics: {field}."
                })

            if field == "overdue_action_items":
                if (
                    summary["assignee"] is not None
                    and not isinstance(summary["assignee"], str)
                ):
                    return build_dimension(0, 0, {
                        "message": "Invalid overdue action-item assignee."
                    })

            matching_index = None

            for meeting_index, meeting in enumerate(meetings):
                if meeting.get("title") != summary["meeting_title"]:
                    continue

                for item_index, item in enumerate(meeting["action_items"]):
                    identity = (meeting_index, item_index)

                    if identity in used_matches:
                        continue

                    if item["action_item"] != summary["action_item"]:
                        continue

                    if normalize(item.get("status")) != normalize(summary["status"]):
                        continue

                    if item.get("due_date") != summary["due_date"]:
                        continue

                    if field == "overdue_action_items":
                        if item.get("assignee") != summary["assignee"]:
                            continue

                    else:
                        assignee = item.get("assignee")

                        if assignee and assignee.strip():
                            continue

                    matching_index = identity
                    break

                if matching_index is not None:
                    break

            if matching_index is None:
                return build_dimension(0, 0, {
                    "message": (
                        f"Inconsistent meeting analytics: {field}."
                    )
                })

            used_matches.add(matching_index)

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

    recognized_severities = {
        "low",
        "medium",
        "high",
        "critical",
    }

    # Status must be explicitly recognized for every record.
    blocker_status_available = all(
        isinstance(blocker.get("status"), str)
        and (
            active_status(blocker.get("status"))
            or completed_status(blocker.get("status"))
        )
        for blocker in blockers
    )

    risk_status_available = all(
        isinstance(risk.get("status"), str)
        and (
            active_status(risk.get("status"))
            or completed_status(risk.get("status"))
        )
        for risk in risks
    )

        # Validate aggregate distributions against detailed records.
    def build_expected_distribution(records, field):
        expected = {}

        for record in records:
            value = record.get(field)

            if value is None:
                if field == "severity":
                    normalized_value = "unspecified"
                else:
                    continue
            else:
                if not isinstance(value, str):
                    return None

                normalized_value = normalize(value)

                if not normalized_value:
                    return None

            expected[normalized_value] = (
                expected.get(normalized_value, 0) + 1
            )

        return expected

    def normalize_distribution(distribution):
        normalized = {}

        for key, count in distribution.items():
            normalized_key = normalize(key)

            if not normalized_key:
                return None

            normalized[normalized_key] = (
                normalized.get(normalized_key, 0) + count
            )

        return normalized

    distribution_checks = [
        ("blocker_status_distribution", blockers, "status"),
        ("blocker_severity_distribution", blockers, "severity"),
        ("risk_status_distribution", risks, "status"),
        ("risk_severity_distribution", risks, "severity"),
    ]

    for distribution_field, records, record_field in distribution_checks:
        expected = build_expected_distribution(records, record_field)

        actual = normalize_distribution(
            analytics[distribution_field]
        )

        if expected is None or actual is None or expected != actual:
            return build_dimension(0, 0, {
                "message": (
                    "Inconsistent meeting analytics: "
                    f"{distribution_field}."
                )
            })

    unclassified_blocker_statuses = sum(
        1
        for blocker in blockers
        if not (
            isinstance(blocker.get("status"), str)
            and (
                active_status(blocker.get("status"))
                or completed_status(blocker.get("status"))
            )
        )
    )

    unclassified_risk_statuses = sum(
        1
        for risk in risks
        if not (
            isinstance(risk.get("status"), str)
            and (
                active_status(risk.get("status"))
                or completed_status(risk.get("status"))
            )
        )
    )

    # Calculate open records only when their status data is complete.
    open_blockers = (
        [
            blocker for blocker in blockers
            if active_status(blocker.get("status"))
        ]
        if blocker_status_available
        else []
    )

    open_risks = (
        [
            risk for risk in risks
            if active_status(risk.get("status"))
        ]
        if risk_status_available
        else []
    )

    # Severity indicators are assessable only when every open
    # record has a recognized severity.
    blocker_severity_available = (
        blocker_status_available
        and all(
            isinstance(blocker.get("severity"), str)
            and normalize(blocker.get("severity"))
            in recognized_severities
            for blocker in open_blockers
        )
    )

    risk_severity_available = (
        risk_status_available
        and all(
            isinstance(risk.get("severity"), str)
            and normalize(risk.get("severity"))
            in recognized_severities
            for risk in open_risks
        )
    )

    unclassified_blocker_severities = sum(
        1
        for blocker in open_blockers
        if (
            not isinstance(blocker.get("severity"), str)
            or normalize(blocker.get("severity"))
            not in recognized_severities
        )
    )

    unclassified_risk_severities = sum(
        1
        for risk in open_risks
        if (
            not isinstance(risk.get("severity"), str)
            or normalize(risk.get("severity"))
            not in recognized_severities
        )
    )

    high_severities = {
    "high",
    "critical",
}

    high_blockers = (
        [
            blocker for blocker in open_blockers
            if normalize(blocker.get("severity")) in high_severities
        ]
        if blocker_severity_available
        else []
    )

    high_risks = (
        [
            risk for risk in open_risks
            if normalize(risk.get("severity")) in high_severities
        ]
        if risk_severity_available
        else []
    )

    # Open blockers: maximum 20.
    blocker_count = len(open_blockers)

    if blocker_count == 0:
        blocker_points = 0
    elif blocker_count == 1:
        blocker_points = 5
    elif blocker_count <= 3:
        blocker_points = 12
    else:
        blocker_points = 20

    # High-severity blockers: maximum 15.
    if len(high_blockers) == 0:
        high_blocker_points = 0
    elif len(high_blockers) == 1:
        high_blocker_points = 8
    else:
        high_blocker_points = 15

    # Open risks: maximum 15.
    risk_count = len(open_risks)

    if risk_count == 0:
        risk_points = 0
    elif risk_count == 1:
        risk_points = 5
    elif risk_count <= 3:
        risk_points = 10
    else:
        risk_points = 15

    # High-severity risks: maximum 10.
    if len(high_risks) == 0:
        high_risk_points = 0
    elif len(high_risks) == 1:
        high_risk_points = 5
    else:
        high_risk_points = 10

    # Overdue actions: maximum 25.
    overdue_count = len(analytics["overdue_action_items"])

    if overdue_count == 0:
        overdue_points = 0
    elif overdue_count == 1:
        overdue_points = 10
    elif overdue_count <= 3:
        overdue_points = 20
    else:
        overdue_points = 25

    # Unassigned actions: maximum 5.
    unassigned_count = len(
        analytics["unassigned_action_items"]
    )

    if unassigned_count == 0:
        unassigned_points = 0
    elif unassigned_count == 1:
        unassigned_points = 3
    else:
        unassigned_points = 5

    # Repeated concerns: maximum 10.
    repeated_blockers = len(analytics["repeated_blockers"])
    repeated_risks = len(analytics["repeated_risks"])

    repeated_points = (
        (5 if repeated_blockers > 0 else 0)
        + (5 if repeated_risks > 0 else 0)
    )

    # Only include indicators supported by complete data.
    available_points = (
        (20 if blocker_status_available else 0)
        + (15 if blocker_severity_available else 0)
        + (15 if risk_status_available else 0)
        + (10 if risk_severity_available else 0)
        + 25
        + 5
        + 10
    )

    evidence = {
        "open_blockers": (
            blocker_count if blocker_status_available else None
        ),
        "high_severity_open_blockers": (
            len(high_blockers)
            if blocker_severity_available
            else None
        ),
        "open_risks": (
            risk_count if risk_status_available else None
        ),
        "high_severity_open_risks": (
            len(high_risks)
            if risk_severity_available
            else None
        ),
        "blocker_status_available": blocker_status_available,
        "risk_status_available": risk_status_available,
        "blocker_severity_available": blocker_severity_available,
        "risk_severity_available": risk_severity_available,
        "unclassified_blocker_statuses": unclassified_blocker_statuses,
        "unclassified_risk_statuses": unclassified_risk_statuses,
        "unclassified_blocker_severities": unclassified_blocker_severities,
        "unclassified_risk_severities": unclassified_risk_severities,
        "overdue_actions": overdue_count,
        "unassigned_actions": unassigned_count,
        "repeated_blockers": repeated_blockers,
        "repeated_risks": repeated_risks,
    }

    points = (
        (blocker_points if blocker_status_available else 0)
        + (high_blocker_points if blocker_severity_available else 0)
        + (risk_points if risk_status_available else 0)
        + (high_risk_points if risk_severity_available else 0)
        + overdue_points
        + unassigned_points
        + repeated_points
    )

    return build_dimension(
        points=points,
        available_points=available_points,
        evidence=evidence,
    )

# ---------------------------------------------------------
# 4. Planning Risk
# ---------------------------------------------------------



def calculate_planning_risk(
    planning_data: dict,
    today: date,
) -> dict:

    if not isinstance(planning_data, dict):
        return build_dimension(0, 0, {
            "message": "Planning analytics must be a valid dictionary."
        })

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

    # Validate sprint records and identifiers.
    sprint_ids = set()

    for sprint in sprints:
        if not isinstance(sprint, dict):
            return build_dimension(0, 0, {
                "message": "Malformed sprint record."
            })

        sprint_id = sprint.get("id")
        sprint_status = sprint.get("status")

        if (
            type(sprint_id) is not int
            or sprint_id <= 0
            or sprint_id in sprint_ids
            or not isinstance(sprint_status, str)
            or not sprint_status.strip()
        ):
            return build_dimension(0, 0, {
                "message": "Invalid sprint identifier or status."
            })

        sprint_ids.add(sprint_id)

    
    # Validate sprint date ranges before checking overlap warnings.
    sprint_date_ranges = {}

    for sprint in sprints:
        try:
            start_date = as_date(sprint.get("start_date"))
        except (TypeError, ValueError, OverflowError):
            start_date = None

        try:
            end_date = as_date(sprint.get("end_date"))
        except (TypeError, ValueError, OverflowError):
            end_date = None

        if (
            start_date is not None
            and end_date is not None
            and start_date <= end_date
        ):
            sprint_date_ranges[sprint["id"]] = (
                start_date,
                end_date,
            )

    # Calculate actual overlapping sprint pairs.
    actual_overlap_pairs = set()
    valid_sprint_ids = list(sprint_date_ranges)

    for index, sprint_id_a in enumerate(valid_sprint_ids):
        start_a, end_a = sprint_date_ranges[sprint_id_a]

        for sprint_id_b in valid_sprint_ids[index + 1:]:
            start_b, end_b = sprint_date_ranges[sprint_id_b]

            if start_a <= end_b and start_b <= end_a:
                actual_overlap_pairs.add(
                    tuple(sorted((sprint_id_a, sprint_id_b)))
                )

    # Validate warning records against actual overlaps.
    overlap_pairs = set()

    for warning in warnings:
        if not isinstance(warning, dict):
            return build_dimension(0, 0, {
                "message": "Malformed planning warning record."
            })

        warning_type = warning.get("type")

        if not isinstance(warning_type, str) or not warning_type.strip():
            return build_dimension(0, 0, {
                "message": "Invalid planning warning type."
            })

        if normalize(warning_type) == "overlapping sprints":
            ids = warning.get("sprint_ids")

            if (
                not isinstance(ids, list)
                or len(ids) != 2
                or type(ids[0]) is not int
                or type(ids[1]) is not int
                or ids[0] == ids[1]
                or ids[0] not in sprint_ids
                or ids[1] not in sprint_ids
            ):
                return build_dimension(0, 0, {
                    "message": "Invalid sprint identifiers in overlap warning."
                })

            pair = tuple(sorted(ids))

            if pair not in actual_overlap_pairs:
                return build_dimension(0, 0, {
                    "message": "Overlap warning does not match sprint dates."
                })

            overlap_pairs.add(pair)

    # Ensure no actual overlap was omitted from the warnings.
    if overlap_pairs != actual_overlap_pairs:
        return build_dimension(0, 0, {
            "message": "Planning overlap warnings are incomplete."
        })

    overlap_count = len(overlap_pairs)


    if overlap_count == 0:
        overlap_points = 0
    elif overlap_count == 1:
        overlap_points = 20
    else:
        overlap_points = 35

    # Parse dates while distinguishing missing and malformed values.
    parsed_sprints = []
    malformed_date_count = 0

    for sprint in sprints:
        parsed_dates = {}

        for field in ("start_date", "end_date"):
            raw_value = sprint.get(field)

            if raw_value is None:
                parsed_dates[field] = {
                    "value": None,
                    "state": "missing",
                }
                continue

            try:
                parsed_value = as_date(raw_value)
            except (TypeError, ValueError, OverflowError):
                parsed_value = None

            if parsed_value is None:
                parsed_dates[field] = {
                    "value": None,
                    "state": "invalid",
                }
                malformed_date_count += 1
            else:
                parsed_dates[field] = {
                    "value": parsed_value,
                    "state": "valid",
                }

        parsed_sprints.append({
            "status": normalize(sprint.get("status")),
            "start_date": parsed_dates["start_date"],
            "end_date": parsed_dates["end_date"],
        })

    # Expired planned sprint indicator.
    expiry_assessable = all(
        sprint["end_date"]["state"] == "valid"
        for sprint in parsed_sprints
        if sprint["status"] == "planned"
    )

    expired_count = sum(
        1
        for sprint in parsed_sprints
        if (
            sprint["status"] == "planned"
            and sprint["end_date"]["state"] == "valid"
            and sprint["end_date"]["value"] < today
        )
    )

    if expired_count == 0:
        expired_points = 0
    elif expired_count == 1:
        expired_points = 15
    else:
        expired_points = 30

    # Invalid date-range indicator.
    invalid_range_assessable = all(
        sprint["start_date"]["state"] == "valid"
        and sprint["end_date"]["state"] == "valid"
        for sprint in parsed_sprints
    )

    invalid_count = sum(
        1
        for sprint in parsed_sprints
        if (
            sprint["start_date"]["state"] == "valid"
            and sprint["end_date"]["state"] == "valid"
            and sprint["start_date"]["value"]
            > sprint["end_date"]["value"]
        )
    )

    if invalid_count == 0:
        invalid_points = 0
    elif invalid_count == 1:
        invalid_points = 10
    else:
        invalid_points = 20

    # Missing date indicator.
    missing_indicator_assessable = malformed_date_count == 0

    missing_count = sum(
        1
        for sprint in parsed_sprints
        for field in ("start_date", "end_date")
        if sprint[field]["state"] == "missing"
    )

    if missing_count == 0:
        missing_points = 0
    elif missing_count == 1:
        missing_points = 8
    else:
        missing_points = 15

    # Calculate only from assessable indicators.
    points = overlap_points
    available_points = 35

    if expiry_assessable:
        points += expired_points
        available_points += 30

    if invalid_range_assessable:
        points += invalid_points
        available_points += 20

    if missing_indicator_assessable:
        points += missing_points
        available_points += 15

    evidence = {
        "overlapping_sprint_pairs": overlap_count,
        "expired_planned_sprints": (
            expired_count if expiry_assessable else None
        ),
        "invalid_date_ranges": (
            invalid_count if invalid_range_assessable else None
        ),
        "missing_sprint_dates": (
            missing_count if missing_indicator_assessable else None
        ),
        "malformed_sprint_date_count": malformed_date_count,
        "expiry_indicator_available": expiry_assessable,
        "invalid_range_indicator_available": invalid_range_assessable,
        "missing_date_indicator_available": missing_indicator_assessable,
    }

    return build_dimension(
        points=points,
        available_points=available_points,
        evidence=evidence,
    )


# ---------------------------------------------------------
# 5. GitHub Activity Risk
# ---------------------------------------------------------




def calculate_github_activity_risk(
    github_data: dict,
    today: date,
) -> dict:

    if not isinstance(github_data, dict):
        return build_dimension(0, 0, {
            "message": "GitHub analytics must be a valid dictionary."
        })

    repositories = github_data.get("repositories")

    if (
        not isinstance(repositories, list)
        or not repositories
        or not all(isinstance(repo, dict) for repo in repositories)
    ):
        return build_dimension(0, 0, {
            "message": "No valid connected repository data available."
        })

    # ---------------------------------------------------------
    # Validate commit data
    # ---------------------------------------------------------

    commit_lists_available = all(
        "commits" in repository
        and isinstance(repository["commits"], list)
        for repository in repositories
    )

    commits = [
        commit
        for repository in repositories
        if isinstance(repository.get("commits"), list)
        for commit in repository["commits"]
    ]

    malformed_commit_count = sum(
        1 for commit in commits
        if not isinstance(commit, dict)
    )

    invalid_commit_timestamp_count = 0
    commit_dates = []

    for commit in commits:
        if not isinstance(commit, dict):
            continue

        try:
            parsed_date = as_date(commit.get("committed_at"))
        except (TypeError, ValueError, OverflowError):
            parsed_date = None

        if parsed_date is None:
            invalid_commit_timestamp_count += 1
        else:
            commit_dates.append(parsed_date)

    commit_records_valid = (
        malformed_commit_count == 0
        and invalid_commit_timestamp_count == 0
    )

    commit_data_available = (
        commit_lists_available
        and commit_records_valid
    )

    future_commit_dates = [
        value for value in commit_dates
        if value > today
    ]

    valid_commit_dates = [
        value for value in commit_dates
        if value <= today
    ]

    commit_points = 0
    inactivity_days = None

    commit_indicator_available = (
        commit_data_available
        and bool(valid_commit_dates)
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

    # ---------------------------------------------------------
    # Validate pull-request data
    # ---------------------------------------------------------

    pull_request_lists_available = all(
        "pull_requests" in repository
        and isinstance(repository["pull_requests"], list)
        for repository in repositories
    )

    pull_requests = [
        pr
        for repository in repositories
        if isinstance(repository.get("pull_requests"), list)
        for pr in repository["pull_requests"]
    ]

    malformed_pr_count = 0
    invalid_pr_state_count = 0
    invalid_pr_update_date_count = 0
    future_pr_update_date_count = 0
    invalid_pr_merge_status_count = 0

    valid_pull_requests = []

    for pr in pull_requests:
        if not isinstance(pr, dict):
            malformed_pr_count += 1
            continue

        state = normalize(pr.get("state"))

        if state not in {"open", "closed"}:
            invalid_pr_state_count += 1
            continue

        if state == "open":
            try:
                updated_date = as_date(pr.get("updated_at"))
            except (TypeError, ValueError, OverflowError):
                updated_date = None

            if updated_date is None:
                invalid_pr_update_date_count += 1
                continue

            if updated_date > today:
                future_pr_update_date_count += 1
                continue

        if state == "closed" and type(pr.get("merged")) is not bool:
            invalid_pr_merge_status_count += 1
            continue

        valid_pull_requests.append(pr)

    pull_request_records_valid = (
        malformed_pr_count == 0
        and invalid_pr_state_count == 0
        and invalid_pr_update_date_count == 0
        and future_pr_update_date_count == 0
        and invalid_pr_merge_status_count == 0
    )

    pull_requests_data_available = (
        pull_request_lists_available
        and pull_request_records_valid
    )

    # ---------------------------------------------------------
    # Stale open PRs: maximum 30.
    # ---------------------------------------------------------

    stale_prs = []

    if pull_requests_data_available:
        for pr in valid_pull_requests:
            if normalize(pr["state"]) == "open":
                updated_date = as_date(pr["updated_at"])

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

    # ---------------------------------------------------------
    # Unmerged closed PRs: maximum 20.
    # ---------------------------------------------------------

    unmerged_closed = [
        pr
        for pr in valid_pull_requests
        if (
            normalize(pr["state"]) == "closed"
            and pr["merged"] is False
        )
    ] if pull_requests_data_available else []

    unmerged_count = len(unmerged_closed)

    if unmerged_count == 0:
        unmerged_points = 0
    elif unmerged_count == 1:
        unmerged_points = 10
    else:
        unmerged_points = 20

    # ---------------------------------------------------------
    # Normalize against available indicators only.
    # ---------------------------------------------------------

    available_points = (
        (50 if commit_indicator_available else 0)
        + (50 if pull_requests_data_available else 0)
    )

    evidence = {
        "repository_count": len(repositories),
        "recorded_commit_count": len(commits),
        "commit_data_available": commit_data_available,
        "commit_indicator_available": commit_indicator_available,
        "malformed_commit_count": malformed_commit_count,
        "invalid_commit_timestamp_count": invalid_commit_timestamp_count,
        "pull_requests_data_available": pull_requests_data_available,
        "malformed_pull_request_count": malformed_pr_count,
        "invalid_pull_request_state_count": invalid_pr_state_count,
        "invalid_pull_request_update_date_count": invalid_pr_update_date_count,
        "future_pull_request_update_date_count": future_pr_update_date_count,
        "invalid_pull_request_merge_status_count": invalid_pr_merge_status_count,
        "future_dated_commit_count": len(future_commit_dates),
        "latest_recorded_commit": (
            max(valid_commit_dates).isoformat()
            if valid_commit_dates else None
        ),
        "commit_inactivity_days": inactivity_days,
        "stale_open_pull_requests": (
            stale_count if pull_requests_data_available else None
        ),
        "unmerged_closed_pull_requests": (
            unmerged_count if pull_requests_data_available else None
        ),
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
    Dimension coverage and indicator coverage are reported separately.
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
    weighted_indicator_coverage = 0

    total_weight = sum(DIMENSION_WEIGHTS.values())

    for name, result in dimensions.items():
        weight = DIMENSION_WEIGHTS[name]

        available_points = result.get("available_points", 0)

        if result["available"]:
            weighted_total += result["score"] * weight
            available_weight += weight

        weighted_indicator_coverage += (
            weight * (available_points / 100)
        )

    if available_weight == 0:
        overall_score = None
        risk_level = "Unavailable"
    else:
        overall_score = round(
            weighted_total / available_weight
        )
        risk_level = classify_risk(overall_score)

    # Coverage by available dimensions.
    dimension_coverage = round(
        (available_weight / total_weight) * 100
    )

    # Coverage by individually assessable indicators.
    indicator_coverage = round(
        (weighted_indicator_coverage / total_weight) * 100
    )

    return {
        "assessment_date": assessment_date.isoformat(),
        "overall_score": overall_score,
        "risk_level": risk_level,
        "data_coverage": dimension_coverage,
        "dimension_coverage": dimension_coverage,
        "indicator_coverage": indicator_coverage,
        "available_weight": available_weight,
        "dimension_scores": dimensions,
    }


