
from datetime import date

from app.services.risk_scoring_service import (
    calculate_overall_risk,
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
