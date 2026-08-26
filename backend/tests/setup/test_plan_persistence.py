from app.setup.confirmation import ConfirmedPlanStore
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.plan_store import PersistentConfirmedPlanStore
from app.setup.schemas import PlanConfirmRequest
from tests.setup.factories import make_classification_summary, make_request


def test_persistent_store_survives_service_recreation_and_updates_status(tmp_path) -> None:
    persistence = PersistentConfirmedPlanStore(tmp_path / "plans")
    service = ConfirmedPlanStore(persistence)
    summary = make_classification_summary()
    request = make_request("hybrid")
    preview = build_plan_preview_v2(summary, request)
    registered = service.register_preview(preview, request, resolve_preview_constraints(summary, request))
    service.confirm(registered.plan_id, PlanConfirmRequest(revision=1))

    restarted = ConfirmedPlanStore(PersistentConfirmedPlanStore(tmp_path / "plans"))
    loaded = restarted.get_latest_record(registered.plan_id)

    assert loaded.status == "confirmed"
    assert loaded.to_confirmed_plan().experiment_plan == registered.plan
    restarted.update_status(registered.plan_id, 1, "running")
    assert restarted.get(registered.plan_id, 1).status == "running"


def test_persistence_contains_no_dataset_preview_or_original_rows(tmp_path) -> None:
    persistence = PersistentConfirmedPlanStore(tmp_path / "plans")
    service = ConfirmedPlanStore(persistence)
    summary = make_classification_summary()
    request = make_request("ai_auto")
    registered = service.register_preview(
        build_plan_preview_v2(summary, request),
        request,
        resolve_preview_constraints(summary, request),
    )

    payload = next((tmp_path / "plans").rglob("revision-*.json")).read_text(encoding="utf-8")

    assert '"preview": [' not in payload
    assert '"P0"' not in payload
    assert '"positive_label": "阳性"' in payload
    assert registered.plan_id in payload
