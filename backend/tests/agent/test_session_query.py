from pathlib import Path

from app.agent.schemas import AgentSession
from app.agent.store import AgentSessionStore
from tests.agent.factories import authorization, goal


def test_sessions_can_be_recovered_by_confirmed_plan(tmp_path: Path):
    store = AgentSessionStore(tmp_path)
    agent_goal = goal()
    agent_authorization = authorization(agent_goal)
    older = AgentSession(confirmed_plan_id="plan-1", goal=agent_goal, authorization=agent_authorization)
    newer = AgentSession(confirmed_plan_id="plan-1", goal=agent_goal, authorization=agent_authorization)
    other = AgentSession(confirmed_plan_id="plan-2", goal=agent_goal, authorization=agent_authorization)
    for value in (older, newer, other):
        store.save(value.session_id, value)
    values = store.list_plan("plan-1")
    assert {item.session_id for item in values} == {older.session_id, newer.session_id}
