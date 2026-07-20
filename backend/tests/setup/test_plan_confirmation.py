import pytest

from app.setup.confirmation import (
    ConfirmedPlanStore,
    PlanConfirmationError,
    check_execution_capability,
)
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.plan_store import PersistentConfirmedPlanStore
from app.setup.schemas import PlanConfirmRequest
from tests.setup.factories import make_classification_summary, make_request, user_decision


def register(store: ConfirmedPlanStore, request=None):
    summary = make_classification_summary()
    request = request or make_request("ai_auto")
    preview = build_plan_preview_v2(summary, request)
    constraints = resolve_preview_constraints(summary, request)
    return store.register_preview(preview, request, constraints)


@pytest.fixture
def store(tmp_path):
    return ConfirmedPlanStore(PersistentConfirmedPlanStore(tmp_path / "plans"))


def test_plan_confirmation_creates_immutable_confirmed_snapshot(store) -> None:
    preview = register(store)

    confirmed = store.confirm(preview.plan_id, PlanConfirmRequest(revision=preview.revision))

    assert confirmed.status == "confirmed"
    assert confirmed.plan_id == preview.plan_id
    assert confirmed.revision == 1
    assert confirmed.experiment_plan == preview.plan
    assert store.get_latest(preview.plan_id).status == "confirmed"


def test_confirmation_rechecks_field_permissions(store) -> None:
    request = make_request("hybrid", {"metric": user_decision("f1", locked=True)})
    summary = make_classification_summary()
    preview = build_plan_preview_v2(summary, request)
    constraints = resolve_preview_constraints(summary, request)
    changed = preview.model_copy(update={
        "plan": preview.plan.model_copy(update={
            "metric": preview.plan.metric.model_copy(update={"primary": "accuracy"})
        })
    })
    registered = store.register_preview(changed, request, constraints)

    with pytest.raises(PlanConfirmationError) as error:
        store.confirm(registered.plan_id, PlanConfirmRequest(revision=1))

    assert error.value.code == "PLAN_CONSTRAINT_VIOLATION"


def test_new_revision_marks_previous_confirmed_plan_stale(store) -> None:
    first = register(store)
    store.confirm(first.plan_id, PlanConfirmRequest(revision=1))
    request = make_request("hybrid", {"metric": user_decision("f1")})
    request.plan_id = first.plan_id
    request.previous_revision = 1

    second = register(store, request)

    assert second.revision == 2
    assert store.get_latest(first.plan_id).status == "draft"
    with pytest.raises(PlanConfirmationError) as error:
        store.confirm(first.plan_id, PlanConfirmRequest(revision=1))
    assert error.value.code == "PLAN_STALE"


def test_revision_conflict_is_rejected(store) -> None:
    first = register(store)
    request = make_request("ai_auto")
    request.plan_id = first.plan_id
    request.previous_revision = 99

    with pytest.raises(PlanConfirmationError) as error:
        register(store, request)

    assert error.value.code == "PLAN_REVISION_CONFLICT"


def test_expired_plan_cannot_be_confirmed(store) -> None:
    preview = register(store)
    store.expire(preview.plan_id, preview.revision)

    with pytest.raises(PlanConfirmationError) as error:
        store.confirm(preview.plan_id, PlanConfirmRequest(revision=preview.revision))

    assert error.value.code == "PLAN_EXPIRED"


def test_group_validation_is_preserved_for_execution() -> None:
    request = make_request("hybrid", {
        "group": user_decision("patient_id"),
        "validation": user_decision("group_k_fold"),
    })
    preview = build_plan_preview_v2(make_classification_summary(), request)

    capability = check_execution_capability(preview.plan)

    assert capability.overall_status == "supported"
    assert capability.can_confirm is True
    validation = next(item for item in capability.items if item.field == "validation")
    assert validation.requested_value == "group_k_fold"
    assert validation.effective_value == "group_k_fold"


def test_deep_budget_is_blocked_before_confirmation() -> None:
    request = make_request("hybrid", {"search_budget": user_decision("deep")})
    preview = build_plan_preview_v2(make_classification_summary(), request)
    capability = check_execution_capability(preview.plan)

    assert capability.overall_status == "unsupported"
    assert capability.can_confirm is False
    assert any(item.field == "search_budget" and item.status == "unsupported" for item in capability.items)
