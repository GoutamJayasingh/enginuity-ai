
from datetime import date

from app.services.risk_scoring_service import (
    calculate_overall_risk,
    calculate_sprint_risk,
    calculate_planning_risk,
    classify_risk,
)

from app.services.risk_scoring_service import (
    calculate_overall_risk,
    calculate_bug_risk,
    calculate_meeting_risk,
    calculate_github_activity_risk,
)

def test_risk_assessment_against_project_sample():

    planning_data = {
        "summary": {
            "total_sprints": 2,
            "total_issues": 1,
            "completed_issues": 0,
            "unfinished_issues": 1,
        },
        "unfinished_issues": [
            {
                "issue_type": "Task",
                "priority": "High",
                "status": "Open",
                "sprint_id": 2,
            }
        ],
        "sprints": [
            {
                "id": 3,
                "name": "Sprint 2",
                "status": "Planned",
                "start_date": "2026-07-22",
                "end_date": "2026-08-05",
                "total_issues": 0,
            },
            {
                "id": 2,
                "name": "Sprint 1",
                "status": "Active",
                "start_date": "2026-08-01",
                "end_date": "2026-08-14",
                "total_issues": 1,
            },
        ],
        "date_consistency_warnings": [
            {
                "type": "expired_sprint_status",
                "sprint_id": 3,
            },
            {
                "type": "expired_sprint_status",
                "sprint_id": 2,
            },
            {
                "type": "overlapping_sprints",
                "sprint_ids": [3, 2],
            },
        ],
    }

    bug_data = {
        "total_project_issues": 1,
        "total_bugs": 0,
        "bugs": [],
    }

    meeting_data = {
        "analytics": {
            "blocker_status_distribution": {"open": 4},
            "blocker_severity_distribution": {
                "Unspecified": 2,
                "high": 2,
            },
            "risk_status_distribution": {"open": 3},
            "risk_severity_distribution": {
                "Unspecified": 2,
                "high": 1,
            },
            "overdue_action_items": [
                {"status": "pending"},
                {"status": "pending"},
            ],
            "unassigned_action_items": [],
            "repeated_blockers": [],
            "repeated_risks": [],
        },
        "meetings": [
            {
                "blockers": [
                    {"status": "open", "severity": None},
                    {"status": "open", "severity": None},
                ],
                "risks": [
                    {"status": "open", "severity": None},
                ],
            },
            {
                "blockers": [
                    {"status": "open", "severity": "high"},
                    {"status": "open", "severity": "high"},
                ],
                "risks": [
                    {"status": "open", "severity": "high"},
                    {"status": "open", "severity": None},
                ],
            },
        ],
    }

    github_data = {
        "repositories": [
            {
                "commits": [
                    {
                        "committed_at": (
                            f"2026-09-{day:02d}T19:47:25"
                        )
                    }
                    for day in [6, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
                ],
                "pull_requests": [],
            }
        ]
    }

    result = calculate_overall_risk(
        bug_data=bug_data,
        meeting_data=meeting_data,
        planning_data=planning_data,
        github_data=github_data,
        today=date(2026, 12, 12),
    )

    assert result["dimension_scores"]["sprint"]["score"] == 60
    assert result["dimension_scores"]["bug"]["score"] == 0
    assert result["dimension_scores"]["meeting"]["score"] == 70
    assert result["dimension_scores"]["planning"]["score"] == 35
    assert result["dimension_scores"]["github_activity"]["score"] == 50

    assert result["overall_score"] == 41
    assert result["risk_level"] == "Moderate"
    assert result["data_coverage"] == 100


def test_bug_risk_with_zero_project_issues():

    result = calculate_bug_risk({
        "total_project_issues": 0,
        "total_bugs": 0,
        "bugs": [],
    })

    assert result["available"] is True
    assert result["score"] == 0

    # Bug concentration cannot be assessed without issues.
    assert result["available_points"] == 80


def test_meeting_risk_without_meeting_details():

    meeting_data = {
        "analytics": {
            "blocker_status_distribution": {},
            "blocker_severity_distribution": {},
            "risk_status_distribution": {},
            "risk_severity_distribution": {},
            "overdue_action_items": [],
            "unassigned_action_items": [],
            "repeated_blockers": [],
            "repeated_risks": [],
        }
    }

    result = calculate_meeting_risk(meeting_data)

    assert result["available"] is False
    assert result["score"] is None


def test_github_risk_without_pull_request_data():

    result = calculate_github_activity_risk(
        {
            "repositories": [
                {
                    "commits": [
                        {
                            "committed_at": "2026-09-06T19:47:25"
                        }
                    ]
                }
            ]
        },
        date(2026, 12, 12),
    )

    # Only commit activity is available.
    assert result["available"] is True
    assert result["available_points"] == 50
    assert result["score"] == 100


def test_sprint_risk_with_missing_active_sprint_issue_count():

    planning_data = {
        "sprints": [
            {
                "id": 1,
                "name": "Sprint 1",
                "status": "Active",
                "start_date": "2027-01-01",
                "end_date": "2027-01-14",
                # total_issues intentionally missing
            }
        ],
        "unfinished_issues": [
            {
                "sprint_id": 1,
                "priority": "High",
                "status": "Open",
            }
        ],
    }

    result = calculate_sprint_risk(
        planning_data=planning_data,
        today=date(2026, 12, 13),
    )

    assert result["available"] is True
    assert result["available_points"] == 80
    assert result["evidence"]["work_concentration_assessable"] is False

def test_planning_risk_without_sprints():

    planning_data = {
        "sprints": [],
        "date_consistency_warnings": [],
    }

    result = calculate_planning_risk(
        planning_data=planning_data,
        today=date(2026, 12, 13),
    )

    assert result["available"] is False
    assert result["score"] is None
    assert result["evidence"]["message"] == (
        "No sprint schedule data available for planning risk assessment."
    )

def test_overall_risk_when_all_dimensions_are_unavailable():

    result = calculate_overall_risk(
        bug_data={},
        meeting_data={},
        planning_data={},
        github_data={},
        today=date(2026, 12, 13),
    )

    assert result["overall_score"] is None
    assert result["risk_level"] == "Unavailable"
    assert result["data_coverage"] == 0
    assert result["available_weight"] == 0

    for dimension in result["dimension_scores"].values():
        assert dimension["available"] is False
        assert dimension["score"] is None

def test_overall_risk_with_only_one_available_dimension():

    bug_data = {
        "total_project_issues": 10,
        "total_bugs": 2,
        "bugs": [
            {
                "issue_type": "Bug",
                "priority": "High",
                "status": "Open",
            },
            {
                "issue_type": "Bug",
                "priority": "Medium",
                "status": "Open",
            },
        ],
    }

    result = calculate_overall_risk(
        bug_data=bug_data,
        meeting_data={},
        planning_data={},
        github_data={},
        today=date(2026, 12, 13),
    )

    bug_dimension = result["dimension_scores"]["bug"]

    assert bug_dimension["available"] is True
    assert result["overall_score"] == bug_dimension["score"]
    assert result["data_coverage"] == 25
    assert result["available_weight"] == 25

    for name in ["sprint", "meeting", "planning", "github_activity"]:
        assert result["dimension_scores"][name]["available"] is False

def test_overall_risk_with_multiple_available_dimensions():

    planning_data = {
        "sprints": [
            {
                "id": 1,
                "name": "Sprint 1",
                "status": "Active",
                "start_date": "2026-12-01",
                "end_date": "2026-12-20",
                "total_issues": 2,
            }
        ],
        "unfinished_issues": [
            {
                "sprint_id": 1,
                "priority": "High",
                "status": "Open",
            },
            {
                "sprint_id": 1,
                "priority": "Medium",
                "status": "Open",
            },
        ],
        "date_consistency_warnings": [],
    }

    bug_data = {
        "total_project_issues": 10,
        "total_bugs": 2,
        "bugs": [
            {
                "issue_type": "Bug",
                "priority": "High",
                "status": "Open",
            },
            {
                "issue_type": "Bug",
                "priority": "Medium",
                "status": "Open",
            },
        ],
    }

    meeting_data = {
        "total_meetings": 1,
        "analytics": {
            "total_action_items": 0,
            "total_blockers": 0,
            "total_risks": 0,
            "action_item_status_distribution": {},
            "blocker_severity_distribution": {},
            "blocker_status_distribution": {},
            "risk_severity_distribution": {},
            "risk_status_distribution": {},
            "overdue_action_items": [],
            "unassigned_action_items": [],
            "repeated_blockers": [],
            "repeated_risks": [],
        },
        "meetings": [],
    }

    result = calculate_overall_risk(
        bug_data=bug_data,
        meeting_data=meeting_data,
        planning_data=planning_data,
        github_data={},
        today=date(2026, 12, 13),
    )

    dimensions = result["dimension_scores"]

    assert dimensions["sprint"]["available"] is True
    assert dimensions["bug"]["available"] is True
    assert dimensions["meeting"]["available"] is True
    assert dimensions["planning"]["available"] is True

    assert dimensions["github_activity"]["available"] is False

    expected_score = round(
        (
            dimensions["sprint"]["score"] * 25
            + dimensions["bug"]["score"] * 25
            + dimensions["meeting"]["score"] * 20
            + dimensions["planning"]["score"] * 20
        ) / 90
    )

    assert result["overall_score"] == expected_score
    assert result["available_weight"] == 90
    assert result["data_coverage"] == 90

def test_risk_level_classification_boundaries():

    expected_results = {
        0: "Low",
        24: "Low",
        25: "Moderate",
        49: "Moderate",
        50: "High",
        74: "High",
        75: "Critical",
        100: "Critical",
    }

    for score, expected_level in expected_results.items():
        assert classify_risk(score) == expected_level

def test_github_risk_ignores_future_dated_commits():

    github_data = {
        "repositories": [
            {
                "commits": [
                    {
                        "committed_at": "2027-01-15T10:00:00",
                    }
                ],
                "pull_requests": [],
            }
        ]
    }

    result = calculate_github_activity_risk(
        github_data=github_data,
        today=date(2026, 12, 13),
    )

    assert result["available"] is True
    assert result["evidence"]["future_dated_commit_count"] == 1
    assert result["evidence"]["latest_recorded_commit"] is None
    assert result["evidence"]["commit_inactivity_days"] is None
    assert result["available_points"] == 50

def test_github_risk_with_missing_repository_commit_data():

    github_data = {
        "repositories": [
            {
                "pull_requests": [],
            }
        ]
    }

    result = calculate_github_activity_risk(
        github_data=github_data,
        today=date(2026, 12, 13),
    )

    assert result["available"] is True
    assert result["evidence"]["commit_data_available"] is False
    assert result["evidence"]["commit_indicator_available"] is False
    assert result["evidence"]["pull_requests_data_available"] is True
    assert result["available_points"] == 50

def test_bug_risk_with_inconsistent_bug_count():

    bug_data = {
        "total_project_issues": 5,
        "total_bugs": 2,
        "bugs": [
            {"status": "Open", "priority": "High"}
        ],
    }

    result = calculate_bug_risk(bug_data)

    assert result["available"] is False
    assert result["score"] is None

def test_bug_risk_when_bugs_exceed_total_issues():

    bug_data = {
        "total_project_issues": 2,
        "total_bugs": 3,
        "bugs": [
            {"status": "Open", "priority": "High"},
            {"status": "Open", "priority": "Medium"},
            {"status": "Open", "priority": "Low"},
        ],
    }

    result = calculate_bug_risk(bug_data)

    assert result["available"] is False
    assert result["score"] is None

def test_bug_risk_with_invalid_count_type():

    bug_data = {
        "total_project_issues": True,
        "total_bugs": 0,
        "bugs": [],
    }

    result = calculate_bug_risk(bug_data)

    assert result["available"] is False
    assert result["score"] is None

def test_meeting_risk_with_invalid_distribution_count():
    meeting_data = {
        "analytics": {
            "blocker_status_distribution": {"open": -1},
            "blocker_severity_distribution": {},
            "risk_status_distribution": {},
            "risk_severity_distribution": {},
            "overdue_action_items": [],
            "unassigned_action_items": [],
            "repeated_blockers": [],
            "repeated_risks": [],
        },
        "meetings": [],
    }

    result = calculate_meeting_risk(meeting_data)

    assert result["available"] is False
    assert result["score"] is None

def test_meeting_risk_with_invalid_blocker_record():
    meeting_data = {
        "analytics": {
            "blocker_status_distribution": {},
            "blocker_severity_distribution": {},
            "risk_status_distribution": {},
            "risk_severity_distribution": {},
            "overdue_action_items": [],
            "unassigned_action_items": [],
            "repeated_blockers": [],
            "repeated_risks": [],
        },
        "meetings": [
            {
                "blockers": ["invalid blocker"],
                "risks": [],
            }
        ],
    }

    result = calculate_meeting_risk(meeting_data)

    assert result["available"] is False
    assert result["score"] is None

def test_meeting_risk_with_missing_nested_risk_data():
    meeting_data = {
        "analytics": {
            "blocker_status_distribution": {},
            "blocker_severity_distribution": {},
            "risk_status_distribution": {},
            "risk_severity_distribution": {},
            "overdue_action_items": [],
            "unassigned_action_items": [],
            "repeated_blockers": [],
            "repeated_risks": [],
        },
        "meetings": [
            {
                "blockers": [],
            }
        ],
    }

    result = calculate_meeting_risk(meeting_data)

    assert result["available"] is False
    assert result["score"] is None