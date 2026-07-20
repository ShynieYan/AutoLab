import pytest
from fastapi import HTTPException

from app.api.routes_plans import confirm_plan, get_plan_state
from app.main import app
from app.setup.confirmation import confirmed_plan_store
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.plan_store import PersistentConfirmedPlanStore
from app.setup.schemas import PlanConfirmRequest
from tests.setup.factories import make_classification_summary, make_request


@pytest.fixture
def route_store(tmp_path, monkeypatch):
    store = type(confirmed_plan_store)(PersistentConfirmedPlanStore(tmp_path / "plans"))
    monkeypatch.setattr("app.api.routes_plans.confirmed_plan_store", store)
    return store


def registered_preview(store):
    summary = make_classification_summary()
    request = make_request("ai_auto")
    preview = build_plan_preview_v2(summary, request)
    return store.register_preview(
        preview,
        request,
        resolve_preview_constraints(summary, request),
    )


def test_confirm_plan_api_and_state_recovery(route_store) -> None:
    preview = registered_preview(route_store)

    confirmed = confirm_plan(
        preview.plan_id,
        PlanConfirmRequest(revision=preview.revision, confirmed_by="user"),
    )

    assert confirmed.status == "confirmed"
    state = get_plan_state(preview.plan_id)
    assert state.confirmed_plan.plan_id == preview.plan_id
    paths = {route.path for route in app.routes}
    assert "/api/plans/{plan_id}/confirm" in paths
    assert "/api/plans/{plan_id}" in paths


def test_confirm_plan_api_returns_structured_error_for_unknown_plan(route_store) -> None:
    with pytest.raises(HTTPException) as error:
        confirm_plan("unknown", PlanConfirmRequest(revision=1, confirmed_by="user"))

    assert error.value.status_code == 404
    assert error.value.detail["code"] == "PLAN_NOT_FOUND"
