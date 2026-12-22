
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.project import Project

from app.agents.bug_agent_service import analyze_project_bugs
from app.agents.meeting_agent_service import analyze_project_meetings
from app.agents.planning_agent_service import analyze_project_planning

from app.services.project_context_service import (
    get_project_github_context,
)

from app.services.risk_scoring_service import calculate_overall_risk

import json

from app.models.risk_report import RiskReport

from datetime import date, datetime

def assess_project_risk(
    project_id: int,
    authenticated_user_id: int,
    db: Session,
    today: date | None = None,
) -> dict:
    """
    Generate a deterministic engineering risk assessment
    using existing specialist analysis services.
    """

    # 1. Verify project ownership before retrieving any data.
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
            detail="Project not found or access denied.",
        )

    # 2. Retrieve specialist analysis.
    bug_data = analyze_project_bugs(
        db=db,
        project_id=project_id,
        authenticated_user_id=authenticated_user_id,
    )

    meeting_data = analyze_project_meetings(
        db=db,
        project_id=project_id,
        authenticated_user_id=authenticated_user_id,
    )

    planning_analysis = analyze_project_planning(
        db=db,
        project_id=project_id,
        authenticated_user_id=authenticated_user_id,
    )

    # 3. Adapt Planning Agent output for the scoring engine.
    # The same planning data supplies Sprint Risk and Planning Risk.
    planning_data = {
        "sprints": planning_analysis["sprints"],
        "unfinished_issues": planning_analysis["unfinished_issues"],
        "date_consistency_warnings": (
            planning_analysis["date_consistency_warnings"]
        ),
    }

    # 4. Retrieve GitHub context after ownership verification.
    github_context = get_project_github_context(
        project_id=project_id,
        db=db,
    )

    # 5. Adapt nested repository data to the scoring input format.
    github_data = {
        "repositories": [
            {
                "id": item["repository"]["id"],
                "name": item["repository"]["name"],
                "commits": item["commits"],
                "pull_requests": item["pull_requests"],
            }
            for item in github_context["repositories"]
        ]
    }

    # 6. Calculate deterministic risk scores.
    assessment = calculate_overall_risk(
        bug_data=bug_data,
        meeting_data=meeting_data,
        planning_data=planning_data,
        github_data=github_data,
        today=today if today is not None else date.today(),
    )

    # 7. Persist the calculated assessment.
    risk_report = persist_risk_assessment(
        project_id=project.id,
        assessment=assessment,
        db=db,
    )

    # 8. Return the assessment and persistence details.
    return {
        "project_id": project.id,
        "project_name": project.name,
        "risk_report_id": risk_report.id,
        "generated_at": (
            risk_report.generated_at.isoformat()
            if risk_report.generated_at
            else None
        ),
        "assessment": assessment,
    }

def persist_risk_assessment(
    project_id: int,
    assessment: dict,
    db: Session,
) -> RiskReport:
    """
    Persist a deterministic engineering risk assessment.
    """

    risk_report = RiskReport(
        project_id=project_id,
        risk_score=assessment["overall_score"],
        risk_level=assessment["risk_level"],
        prediction=(
            f"Overall engineering risk is "
            f"{assessment['risk_level']} "
            f"({assessment['overall_score']}/100)."
        ),
        reason=json.dumps(assessment),
        generated_at=datetime.utcnow(),
    )

    db.add(risk_report)

    try:
        db.commit()
        db.refresh(risk_report)

    except Exception:
        db.rollback()
        raise

    return risk_report
