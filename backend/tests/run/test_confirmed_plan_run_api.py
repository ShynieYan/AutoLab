import pytest
from fastapi import HTTPException

from app.api import routes_run
from app.run.store import InMemoryRunStore
from app.setup.confirmation import ConfirmedPlanStore
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.plan_store import PersistentConfirmedPlanStore
from app.setup.schemas import PlanConfirmRequest
from tests.analyst.factories import make_result
from tests.setup.factories import make_classification_summary, make_request


@pytest.fixture
def context(tmp_path, monkeypatch):
    plan_store = ConfirmedPlanStore(PersistentConfirmedPlanStore(tmp_path / "plans"))
    run_store = InMemoryRunStore(tmp_path / "runs")
    monkeypatch.setattr(routes_run, "confirmed_plan_store", plan_store)
    monkeypatch.setattr(routes_run, "default_run_store", run_store)
    summary = make_classification_summary()
    monkeypatch.setattr(routes_run, "load_dataset_summary", lambda dataset_id: summary)

    def fake_start(plan, store, **trace):
        record = store.create_run(experiment_id=plan.experiment_name, **trace)
        store.set_result(record.run_id, make_result())
        return record.result

    monkeypatch.setattr(routes_run, "start_run", fake_start)
    request = make_request("hybrid")
    preview = plan_store.register_preview(
        build_plan_preview_v2(summary, request),
        request,
        resolve_preview_constraints(summary, request),
    )
    return plan_store, run_store, summary, preview


def test_confirmed_plan_id_starts_run_and_records_provenance(context) -> None:
    plan_store, run_store, _summary, preview = context
    plan_store.confirm(preview.plan_id, PlanConfirmRequest(revision=preview.revision))

    response = routes_run.start_run_api(routes_run.RunStartRequest(confirmed_plan_id=preview.plan_id))

    record = run_store.get_run(response.run_id)
    assert response.plan_id == preview.plan_id
    assert record.plan_revision == preview.revision
    assert record.control_mode == "hybrid"
    assert record.confirmed_at is not None
    assert plan_store.get_latest_record(preview.plan_id).status == "completed"


def test_unconfirmed_latest_revision_is_rejected(context) -> None:
    _plan_store, _run_store, _summary, preview = context

    with pytest.raises(HTTPException) as error:
        routes_run.start_run_api(routes_run.RunStartRequest(confirmed_plan_id=preview.plan_id))

    assert error.value.status_code == 409
    assert error.value.detail["code"] == "PLAN_NOT_CONFIRMED"


def test_old_revision_cannot_bypass_new_draft_revision(context) -> None:
    plan_store, _run_store, summary, preview = context
    plan_store.confirm(preview.plan_id, PlanConfirmRequest(revision=1))
    request = make_request("hybrid")
    request.plan_id = preview.plan_id
    request.previous_revision = 1
    plan_store.register_preview(
        build_plan_preview_v2(summary, request),
        request,
        resolve_preview_constraints(summary, request),
    )

    with pytest.raises(HTTPException) as error:
        routes_run.start_run_api(routes_run.RunStartRequest(confirmed_plan_id=preview.plan_id))

    assert error.value.detail["code"] == "PLAN_NOT_CONFIRMED"


def test_legacy_experiment_plan_start_remains_supported(context) -> None:
    _plan_store, run_store, _summary, preview = context

    response = routes_run.start_run_api(routes_run.RunStartRequest(experiment_plan=preview.plan))

    record = run_store.get_run(response.run_id)
    assert response.plan_id is None
    assert record.plan_id is None
    assert record.status.value == "COMPLETED"
