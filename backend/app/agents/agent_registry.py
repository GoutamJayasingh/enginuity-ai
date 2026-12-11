from sqlalchemy.orm import Session

from app.agents.sprint_agent import create_sprint_agent_node
from app.agents.bug_agent import create_bug_agent_node
from app.agents.meeting_agent import create_meeting_agent_node
from app.agents.planning_agent import create_planning_agent_node
from app.agents.integration_agent import create_integration_agent_node


def create_agent_registry(db: Session) -> dict:
    """Create all specialist agent nodes for the current DB session."""

    return {
        "sprint": create_sprint_agent_node(db),
        "bug": create_bug_agent_node(db),
        "meeting": create_meeting_agent_node(db),
        "planning": create_planning_agent_node(db),
        "integration": create_integration_agent_node(),
    }