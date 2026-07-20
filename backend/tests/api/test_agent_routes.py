import pytest
from fastapi import HTTPException

from app.api import routes_agent
from tests.agent.test_service import context


def test_agent_create_authorize_dry_run_and_detail_api(tmp_path, monkeypatch) -> None:
    service, _runs, _confirmed, request = context(tmp_path)
    monkeypatch.setattr(routes_agent, "default_agent_service", service)
    created = routes_agent.create_session(request)
    authorized = routes_agent.authorize_session(created.session_id)
    dry = routes_agent.dry_run(created.session_id)
    detail = routes_agent.get_session(created.session_id)
    assert authorized.status == "authorized"
    assert dry.candidate_plan.permission_report["allowed"] is True
    assert detail.session.session_id == created.session_id


def test_agent_api_missing_session_is_structured_404(tmp_path, monkeypatch) -> None:
    service, _runs, _confirmed, _request = context(tmp_path)
    monkeypatch.setattr(routes_agent, "default_agent_service", service)
    with pytest.raises(HTTPException) as error:
        routes_agent.get_session("session_missing")
    assert error.value.status_code == 404
    assert error.value.detail["code"] == "SESSION_NOT_FOUND"
