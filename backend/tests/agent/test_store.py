import pytest

from app.agent.schemas import AgentRound, LineageEvent
from app.agent.store import AgentRoundStore, AgentSessionStore, LineageStore, VersionConflictError
from tests.agent.factories import session


def test_session_round_and_lineage_survive_restart(tmp_path) -> None:
    value = session()
    sessions = AgentSessionStore(tmp_path)
    sessions.save(value.session_id, value)
    updated = sessions.update(value.model_copy(update={"status": "authorized"}), 1)
    with pytest.raises(VersionConflictError):
        sessions.update(updated, 1)
    assert AgentSessionStore(tmp_path).get(value.session_id).status == "authorized"

    round_value = AgentRound(session_id=value.session_id, round_number=1, round_objective="建立基线")
    AgentRoundStore(tmp_path).save(round_value.round_id, round_value)
    event = LineageEvent(session_id=value.session_id, round_id=round_value.round_id, event_type="round_created", entity_type="round", entity_id=round_value.round_id, actor_type="system", reason_code="BASELINE", reason="建立基线")
    lineage = LineageStore(tmp_path)
    lineage.append(event); lineage.append(event)
    assert len(LineageStore(tmp_path).list_session(value.session_id)) == 1
