
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.services.risk_assessment_service import assess_project_risk


@patch("app.services.risk_assessment_service.get_project_github_context")
@patch("app.services.risk_assessment_service.analyze_project_planning")
@patch("app.services.risk_assessment_service.analyze_project_meetings")
@patch("app.services.risk_assessment_service.analyze_project_bugs")
def test_assess_project_risk_rejects_unauthorized_project(
    mock_bugs,
    mock_meetings,
    mock_planning,
    mock_github,
):
    db = MagicMock()

    # Simulate a project that does not belong to the user.
    db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(HTTPException) as exc_info:
        assess_project_risk(
            project_id=10,
            authenticated_user_id=99,
            db=db,
        )

    assert exc_info.value.status_code == 404

    # No specialist analysis or GitHub retrieval should occur.
    mock_bugs.assert_not_called()
    mock_meetings.assert_not_called()
    mock_planning.assert_not_called()
    mock_github.assert_not_called()


from types import SimpleNamespace

import app.services.risk_assessment_service as risk_service


def test_assess_project_risk_orchestrates_analysis_and_scoring(
    monkeypatch,
):
    db = MagicMock()

    project = SimpleNamespace(
        id=10,
        name="Test Project",
    )

    db.query.return_value.filter.return_value.first.return_value = project

    bug_data = {
        "total_project_issues": 2,
        "total_bugs": 1,
        "bugs": [
            {"priority": "High", "status": "Open"}
        ],
    }

    meeting_data = {
        "analytics": {},
        "meetings": [],
    }

    planning_data = {
        "sprints": [
            {
                "id": 1,
                "status": "active",
                "total_issues": 2,
                "start_date": "2026-12-01",
                "end_date": "2026-12-31",
            }
        ],
        "unfinished_issues": [
            {
                "id": 5,
                "sprint_id": 1,
                "priority": "High",
                "status": "Open",
            }
        ],
        "date_consistency_warnings": [],
    }

    github_context = {
        "repositories": [
            {
                "repository": {
                    "id": 7,
                    "name": "test-repo",
                },
                "commits": [
                    {
                        "sha": "abc123",
                        "committed_at": "2026-12-20T10:00:00",
                    }
                ],
                "pull_requests": [
                    {
                        "github_id": 100,
                        "state": "open",
                        "merged": False,
                        "updated_at": "2026-12-20T12:00:00",
                    }
                ],
            }
        ]
    }

    expected_assessment = {
        "overall_score": 35,
        "risk_level": "Moderate",
        "dimension_scores": {},
    }

    mock_bugs = MagicMock(return_value=bug_data)
    mock_meetings = MagicMock(return_value=meeting_data)
    mock_planning = MagicMock(return_value=planning_data)
    mock_github = MagicMock(return_value=github_context)
    mock_scoring = MagicMock(return_value=expected_assessment)

    mock_persist = MagicMock(
        return_value=SimpleNamespace(
            id=123,
            generated_at=None,
        )
    )

    monkeypatch.setattr(
        risk_service,
        "analyze_project_bugs",
        mock_bugs,
    )
    monkeypatch.setattr(
        risk_service,
        "analyze_project_meetings",
        mock_meetings,
    )
    monkeypatch.setattr(
        risk_service,
        "analyze_project_planning",
        mock_planning,
    )
    monkeypatch.setattr(
        risk_service,
        "get_project_github_context",
        mock_github,
    )
    monkeypatch.setattr(
        risk_service,
        "calculate_overall_risk",
        mock_scoring,
    )
    monkeypatch.setattr(
        risk_service,
        "persist_risk_assessment",
        mock_persist,
    )

    result = risk_service.assess_project_risk(
        project_id=10,
        authenticated_user_id=99,
        db=db,
    )

    mock_bugs.assert_called_once_with(
        db=db,
        project_id=10,
        authenticated_user_id=99,
    )
    mock_meetings.assert_called_once_with(
        db=db,
        project_id=10,
        authenticated_user_id=99,
    )
    mock_planning.assert_called_once_with(
        db=db,
        project_id=10,
        authenticated_user_id=99,
    )

    mock_github.assert_called_once_with(
        project_id=10,
        db=db,
    )

    scoring_inputs = mock_scoring.call_args.kwargs

    assert scoring_inputs["bug_data"] == bug_data
    assert scoring_inputs["meeting_data"] == meeting_data
    assert scoring_inputs["planning_data"] == {
        "sprints": planning_data["sprints"],
        "unfinished_issues": planning_data["unfinished_issues"],
        "date_consistency_warnings": [],
    }

    assert scoring_inputs["github_data"] == {
        "repositories": [
            {
                "id": 7,
                "name": "test-repo",
                "commits": github_context["repositories"][0]["commits"],
                "pull_requests": github_context["repositories"][0]["pull_requests"],
            }
        ]
    }

    assert result == {
        "project_id": 10,
        "project_name": "Test Project",
        "risk_report_id": 123,
        "generated_at": None,
        "assessment": expected_assessment,
    }

    mock_persist.assert_called_once_with(
        project_id=10,
        assessment=expected_assessment,
        db=db,
    )


from datetime import date


def test_assessment_service_uses_real_risk_scoring(
    monkeypatch,
):
    db = MagicMock()

    project = SimpleNamespace(
        id=10,
        name="Sample Engineering Project",
    )

    db.query.return_value.filter.return_value.first.return_value = project

    planning_analysis = {
        "sprints": [
            {
                "id": 2,
                "name": "Sprint 1",
                "status": "Active",
                "start_date": "2026-08-01",
                "end_date": "2026-08-14",
                "total_issues": 1,
            },
            {
                "id": 3,
                "name": "Sprint 2",
                "status": "Planned",
                "start_date": "2026-07-22",
                "end_date": "2026-08-05",
                "total_issues": 0,
            },
        ],
        "unfinished_issues": [
            {
                "id": 5,
                "issue_type": "Task",
                "priority": "High",
                "status": "Open",
                "sprint_id": 2,
            }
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
                {
                    "meeting_title": "Meeting 1",
                    "action_item": "Configure cache",
                    "assignee": "Rahul",
                    "due_date": "2026-10-16T00:00:00",
                    "status": "pending",
                },
                {
                    "meeting_title": "Meeting 2",
                    "action_item": "Fix authentication endpoint",
                    "assignee": "Rahul",
                    "due_date": "2026-10-15T00:00:00",
                    "status": "pending",
                },
            ],
            "unassigned_action_items": [],
            "repeated_blockers": [],
            "repeated_risks": [],
        },
        "meetings": [
            {
                "title": "Meeting 1",
                "action_items": [
                    {
                        "action_item": "Configure cache",
                        "assignee": "Rahul",
                        "due_date": "2026-10-16T00:00:00",
                        "status": "pending",
                    }
                ],
                "blockers": [
                    {"status": "open", "severity": None},
                    {"status": "open", "severity": None},
                ],
                "risks": [
                    {"status": "open", "severity": None},
                ],
            },
            {
                "title": "Meeting 2",
                "action_items": [
                    {
                        "action_item": "Fix authentication endpoint",
                        "assignee": "Rahul",
                        "due_date": "2026-10-15T00:00:00",
                        "status": "pending",
                    }
                ],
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

    github_context = {
        "repositories": [
            {
                "repository": {"id": 7, "name": "sample-repo"},
                "commits": [
                    {"committed_at": f"2026-09-{day:02d}T19:47:25"}
                    for day in [6, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
                ],
                "pull_requests": [],
            }
        ]
    }

    monkeypatch.setattr(
        risk_service,
        "analyze_project_bugs",
        lambda **kwargs: bug_data,
    )
    monkeypatch.setattr(
        risk_service,
        "analyze_project_meetings",
        lambda **kwargs: meeting_data,
    )
    monkeypatch.setattr(
        risk_service,
        "analyze_project_planning",
        lambda **kwargs: planning_analysis,
    )
    monkeypatch.setattr(
        risk_service,
        "get_project_github_context",
        lambda **kwargs: github_context,
    )

    # Keep the production scoring implementation.
    # Freeze its assessment date for reproducibility.
    result = risk_service.assess_project_risk(
        project_id=10,
        authenticated_user_id=99,
        db=db,
    )

    assert result["project_id"] == 10
    assert result["assessment"]["dimension_scores"]["sprint"]["score"] == 60
    assert result["assessment"]["dimension_scores"]["bug"]["score"] == 0
    assert result["assessment"]["dimension_scores"]["planning"]["score"] == 35

import json
import app.services.risk_assessment_service as risk_service


def test_persist_risk_assessment(monkeypatch):
    db = MagicMock()

    assessment = {
        "overall_score": 42,
        "risk_level": "Moderate",
        "dimension_scores": {
            "sprint": {"score": 60, "risk_level": "High"},
            "bug": {"score": 20, "risk_level": "Low"},
        },
        "dimension_coverage": 100,
    }

    result = risk_service.persist_risk_assessment(
        project_id=10,
        assessment=assessment,
        db=db,
    )

    saved_report = db.add.call_args[0][0]

    assert saved_report.project_id == 10
    assert saved_report.risk_score == 42
    assert saved_report.risk_level == "Moderate"
    assert saved_report.prediction == (
        "Overall engineering risk is Moderate (42/100)."
    )

    assert json.loads(saved_report.reason) == assessment

    db.add.assert_called_once()
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(saved_report)

    assert result is saved_report