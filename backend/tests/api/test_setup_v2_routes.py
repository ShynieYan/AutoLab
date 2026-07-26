import pytest
from fastapi import HTTPException

from app.api import routes_planner, routes_setup
from app.planner.schemas import PlannerInput
from app.setup.schemas import PlanConfirmRequest, SetupReviewRequest
from app.setup.confirmation import ConfirmedPlanStore
from app.setup.plan_store import PersistentConfirmedPlanStore
from tests.planner.factories import make_dataset, make_draft
from tests.setup.factories import make_classification_summary, make_request


def test_setup_review_route_returns_rule_based_chinese_review(monkeypatch) -> None:
    summary = make_classification_summary()
    monkeypatch.setattr(routes_setup, "load_dataset_summary", lambda dataset_id: summary)

    review = routes_setup.review_dataset_for_experiment(SetupReviewRequest(dataset_id=summary.dataset_id))

    assert review.source == "rule_based"
    assert any(risk.title == "类别分布不均衡" for risk in review.risks)


def test_planner_preview_v2_route_uses_authoritative_dataset_context(monkeypatch, tmp_path) -> None:
    summary = make_classification_summary()
    monkeypatch.setattr(routes_planner, "load_dataset_summary", lambda dataset_id: summary)
    monkeypatch.setattr(routes_planner, "confirmed_plan_store", ConfirmedPlanStore(PersistentConfirmedPlanStore(tmp_path / "plans")))

    preview = routes_planner.create_plan_preview_v2(make_request("hybrid"))

    assert preview.dataset_id == summary.dataset_id
    assert preview.plan.dataset_id == summary.dataset_id


def test_planner_preview_v2_returns_409_when_confirmed_plan_was_used(monkeypatch, tmp_path) -> None:
    summary = make_classification_summary()
    request = make_request("hybrid")
    plans = ConfirmedPlanStore(PersistentConfirmedPlanStore(tmp_path / "plans"))
    monkeypatch.setattr(routes_planner, "load_dataset_summary", lambda dataset_id: summary)
    monkeypatch.setattr(routes_planner, "confirmed_plan_store", plans)
    preview = routes_planner.create_plan_preview_v2(request)
    plans.confirm(preview.plan_id, PlanConfirmRequest(revision=preview.revision))
    plans.update_status(preview.plan_id, preview.revision, "running")
    request.plan_id = preview.plan_id
    request.previous_revision = preview.revision

    with pytest.raises(HTTPException) as error:
        routes_planner.create_plan_preview_v2(request)

    assert error.value.status_code == 409
    assert error.value.detail["code"] == "PLAN_LOCKED_AFTER_RUN"
    assert "已确认方案不可修改" in error.value.detail["message"]


def test_planner_preview_v2_returns_structured_422_for_expert_missing_fields(monkeypatch) -> None:
    summary = make_classification_summary()
    monkeypatch.setattr(routes_planner, "load_dataset_summary", lambda dataset_id: summary)

    with pytest.raises(HTTPException) as error:
        routes_planner.create_plan_preview_v2(make_request("expert"))

    assert error.value.status_code == 422
    assert error.value.detail["code"] == "setup_v2_validation_failed"
    assert set(error.value.detail["fields"]) == {"metric", "validation", "models", "search_budget"}


def test_existing_p0_planner_route_behavior_is_unchanged() -> None:
    planner_input = PlannerInput(dataset_summary=make_dataset(), draft=make_draft())

    old_preview = routes_planner.create_plan_preview(planner_input.model_dump())
    old_rule_based = routes_planner.create_rule_based_plan(planner_input)

    assert old_preview == old_rule_based
    assert "control_mode" not in old_preview.model_dump()
