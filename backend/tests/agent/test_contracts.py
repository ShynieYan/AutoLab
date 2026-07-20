import json
import pytest
from pydantic import ValidationError

from app.agent.schemas import AgentAuthorization, GoalObjective
from tests.agent.factories import authorization, goal, session


def test_agent_protocols_json_round_trip_and_frozen_goal() -> None:
    value = session()
    restored = value.model_validate_json(value.model_dump_json())
    assert restored == value
    json.dumps(value.model_dump(mode="json"), allow_nan=False)
    with pytest.raises(ValidationError):
        value.goal.revision = 2


def test_goal_requires_one_primary_and_threshold_value() -> None:
    value = goal()
    with pytest.raises(ValidationError):
        value.model_copy(update={"objectives": [value.objectives[0]]}).model_validate(value.model_copy(update={"objectives": [value.objectives[0]]}).model_dump())
    with pytest.raises(ValidationError):
        GoalObjective(objective_id="bad", metric="recall", operator=">=", priority="required", reason="bad")


def test_assistant_requires_every_action() -> None:
    value = authorization()
    with pytest.raises(ValidationError):
        AgentAuthorization(**{**value.model_dump(), "interaction_mode": "assistant", "approval_policy": "boundary_only"})
