from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db

from app.api.auth import get_current_user

from app.models.user import User

from app.schemas.sprint import (
    SprintCreate,
    SprintUpdate,
    SprintResponse,
    SprintStatusUpdate,
    SprintProgressResponse,
    SprintSummaryResponse
)

from app.services.sprint_service import (
    create_sprint,
    get_project_sprints,
    get_sprint_by_id,
    update_sprint,
    delete_sprint,
    update_sprint_status,
    get_sprint_progress,
    get_sprint_summary
)

from fastapi import HTTPException, status

from app.dependencies.current_user import (
    get_current_user as get_authenticated_user
)

from app.agents.planning_agent_service import (
    analyze_project_planning
)

router = APIRouter(
    prefix="/sprints",
    tags=["Sprint Management"]
)

@router.post(
    "/projects/{project_id}",
    response_model=SprintResponse
)
def create_new_sprint(
    project_id: int,
    sprint: SprintCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return create_sprint(
        project_id=project_id,
        sprint=sprint,
        db=db
    )

@router.get(
    "/projects/{project_id}",
    response_model=list[SprintResponse]
)
def get_sprints(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return get_project_sprints(
        project_id,
        db
    )

@router.get(
    "/{sprint_id}",
    response_model=SprintResponse
)
def get_sprint(
    sprint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return get_sprint_by_id(
        sprint_id,
        db
    )

@router.put(
    "/{sprint_id}",
    response_model=SprintResponse
)
def update_existing_sprint(
    sprint_id: int,
    sprint_update: SprintUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return update_sprint(
        sprint_id,
        sprint_update,
        db
    )

@router.delete("/{sprint_id}")
def remove_sprint(
    sprint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return delete_sprint(
        sprint_id,
        db
    )


@router.patch("/{sprint_id}/status", response_model=SprintResponse)
def update_sprint_status_endpoint(
    sprint_id: int,
    sprint_status: SprintStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return update_sprint_status(
        sprint_id,
        sprint_status.status,
        db
    )

@router.get(
    "/{sprint_id}/progress",
    response_model=SprintProgressResponse
)
def get_sprint_progress_endpoint(
    sprint_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return get_sprint_progress(
        sprint_id,
        db
    )

@router.get(
    "/{sprint_id}/summary",
    response_model=SprintSummaryResponse
)
def get_sprint_summary_endpoint(
    sprint_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return get_sprint_summary(
        sprint_id,
        db
    )

@router.get("/projects/{project_id}/planning-analytics")
def get_project_planning_analytics(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_authenticated_user),
):
    try:
        return analyze_project_planning(
            db=db,
            project_id=project_id,
            authenticated_user_id=current_user.id,
        )

    except HTTPException:
        raise

    except PermissionError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found or access denied.",
        )