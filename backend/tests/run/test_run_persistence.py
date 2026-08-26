from app.run.schemas import ExperimentMetadata, RunStatus
from app.run.store import InMemoryRunStore
from app.api import routes_run
from app.results.context_store import InMemoryResultsContextStore
from app.setup.confirmation import ConfirmedPlanStore
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.plan_store import PersistentConfirmedPlanStore
from app.setup.schemas import PlanConfirmRequest
from tests.analyst.factories import make_result
from tests.setup.factories import make_classification_summary, make_request


def confirmed_plan(tmp_path):
    service = ConfirmedPlanStore(PersistentConfirmedPlanStore(tmp_path / "plans"))
    summary = make_classification_summary()
    request = make_request("hybrid")
    preview = service.register_preview(
        build_plan_preview_v2(summary, request), request, resolve_preview_constraints(summary, request)
    )
    return service.confirm(preview.plan_id, PlanConfirmRequest(revision=1))


def test_run_record_survives_store_recreation_with_plan_snapshot(tmp_path) -> None:
    confirmed = confirmed_plan(tmp_path)
    root = tmp_path / "runs"
    store = InMemoryRunStore(root)
    record = store.create_run(
        experiment_id=confirmed.experiment_plan.experiment_name,
        plan_id=confirmed.plan_id,
        plan_revision=confirmed.revision,
        control_mode=confirmed.experiment_control.mode,
        confirmed_at=confirmed.confirmed_at,
        confirmed_plan_snapshot=confirmed,
        experiment_plan_snapshot=confirmed.experiment_plan,
        experiment_metadata=ExperimentMetadata(
            dataset_id=confirmed.dataset_id,
            task_type="classification",
            target="target",
            metric="macro_f1",
            validation="stratified_k_fold",
            models=["random_forest"],
            search_budget="standard",
        ),
    )
    store.set_status(record.run_id, RunStatus.RUNNING)
    store.set_result(record.run_id, make_result())

    restarted = InMemoryRunStore(root)
    loaded = restarted.get_run(record.run_id)

    assert loaded.status == RunStatus.COMPLETED
    assert loaded.plan_id == confirmed.plan_id
    assert loaded.confirmed_plan_snapshot.field_decisions["metric"].reason
    assert loaded.experiment_metadata.target == "target"


def test_persisted_run_record_contains_no_dataset_rows(tmp_path) -> None:
    confirmed = confirmed_plan(tmp_path)
    store = InMemoryRunStore(tmp_path / "runs")
    record = store.create_run(
        experiment_id="experiment",
        confirmed_plan_snapshot=confirmed,
        experiment_plan_snapshot=confirmed.experiment_plan,
    )
    payload = (store.run_dir(record.run_id) / "run_record.json").read_text(encoding="utf-8")

    assert '"preview"' not in payload
    assert '"P0"' not in payload
    assert '"positive_label": "阳性"' in payload


def test_results_summary_context_is_restored_from_persisted_run(tmp_path, monkeypatch) -> None:
    confirmed = confirmed_plan(tmp_path)
    root = tmp_path / "runs"
    store = InMemoryRunStore(root)
    record = store.create_run(
        experiment_id=confirmed.experiment_plan.experiment_name,
        plan_id=confirmed.plan_id,
        plan_revision=confirmed.revision,
        control_mode=confirmed.experiment_control.mode,
        confirmed_at=confirmed.confirmed_at,
        confirmed_plan_snapshot=confirmed,
        experiment_plan_snapshot=confirmed.experiment_plan,
    )
    store.set_result(record.run_id, make_result())
    restarted = InMemoryRunStore(root)
    contexts = InMemoryResultsContextStore()
    monkeypatch.setattr(routes_run, "default_run_store", restarted)
    monkeypatch.setattr(routes_run, "default_results_context_store", contexts)
    monkeypatch.setattr(routes_run, "load_dataset_summary", lambda dataset_id: make_classification_summary())

    response = routes_run.get_run_summary_api(record.run_id)

    assert response.experiment_source.plan_id == confirmed.plan_id
    assert contexts.get(record.run_id).plan == confirmed.experiment_plan
