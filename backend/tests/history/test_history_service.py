import pytest

from app.evaluation.service import build_evaluation_artifact
from app.evaluation.store import PersistentEvaluationArtifactStore
from app.history.service import ExperimentHistoryService
from app.run.schemas import ExperimentMetadata, RunReproducibilityEvidence, RunStatus
from app.run.store import PersistentRunStore
from tests.analyst.factories import make_result
from tests.evaluation.factories import binary_oof
from tests.setup.factories import make_classification_summary, make_request
from app.setup.confirmation import ConfirmedPlanStore
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.plan_store import PersistentConfirmedPlanStore
from app.setup.schemas import PlanConfirmRequest
from app.agent.schemas import AgentRound, AgentSession
from app.agent.store import AgentRoundStore, AgentSessionStore
from tests.agent.factories import authorization, goal


def _confirmed(tmp_path):
    store = ConfirmedPlanStore(PersistentConfirmedPlanStore(tmp_path / "plans"))
    summary, request = make_classification_summary(), make_request("hybrid")
    preview = store.register_preview(
        build_plan_preview_v2(summary, request), request,
        resolve_preview_constraints(summary, request),
    )
    return store.confirm(preview.plan_id, PlanConfirmRequest(revision=1))


def _run(run_store, confirmed, score_shift=0.0, execution_mode="single_run"):
    record = run_store.create_run(
        experiment_id=confirmed.experiment_plan.experiment_name,
        plan_id=confirmed.plan_id, plan_revision=confirmed.revision,
        control_mode=confirmed.experiment_control.mode,
        execution_mode=execution_mode,
        confirmed_at=confirmed.confirmed_at,
        confirmed_plan_snapshot=confirmed,
        experiment_plan_snapshot=confirmed.experiment_plan,
        experiment_metadata=ExperimentMetadata(
            dataset_id=confirmed.dataset_id, task_type="classification", target="target",
            metric="macro_f1", validation="stratified_k_fold",
            models=["random_forest"], search_budget="standard",
        ),
    )
    run_store.set_status(record.run_id, RunStatus.RUNNING)
    result = make_result()
    if score_shift:
        result.ranking[0].score += score_shift
    run_store.set_result(record.run_id, result)
    return record


def test_history_lists_persisted_runs_and_real_timeline(tmp_path) -> None:
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    record = _run(runs, _confirmed(tmp_path))
    service = ExperimentHistoryService(PersistentRunStore(tmp_path / "runs"), artifacts)

    history = service.list_history()
    detail = service.get_detail(record.run_id)

    assert history.total == 1
    assert history.items[0].plan_revision == 1
    assert [item.code for item in detail.timeline if item.status == "recorded"] == [
        "data_reviewed", "plan_generated", "plan_confirmed", "run_started", "training_completed", "result_generated"
    ]
    assert detail.timeline[0].code == "data_reviewed"
    assert detail.timeline[0].status == "recorded"


def test_compare_uses_confirmed_design_results_and_rule_source(tmp_path) -> None:
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    confirmed = _confirmed(tmp_path)
    a, b = _run(runs, confirmed), _run(runs, confirmed, 0.03)
    evidence = RunReproducibilityEvidence(
        evidence_status="complete", dataset_sha256="a" * 64,
        confirmed_plan_sha256="b" * 64, compiled_yaml_sha256="c" * 64,
        random_seed=42, split_fingerprint="d" * 64,
    )
    runs.set_reproducibility(a.run_id, evidence)
    runs.set_reproducibility(b.run_id, evidence)
    artifact = build_evaluation_artifact(
        "random_forest", 1, "binary_classification", "stratified_k_fold",
        "macro_f1", binary_oof(), "predict_proba", detail_level="full",
    )
    artifacts.save_run_artifacts(a.run_id, {"random_forest": artifact}, [])
    artifacts.save_run_artifacts(b.run_id, {"random_forest": artifact}, [])

    comparison = ExperimentHistoryService(runs, artifacts).compare(a.run_id, b.run_id)

    assert comparison.result_comparison.directly_comparable is True
    assert comparison.result_comparison.score_delta == pytest.approx(0.03)
    assert comparison.result_comparison.evaluation_metrics_a
    assert all(item.source == "Experiment History" for item in comparison.insights)
    assert comparison.comparability.status == "comparable"


def test_compare_with_same_dataset_id_but_different_hash_is_not_comparable(tmp_path) -> None:
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    confirmed = _confirmed(tmp_path)
    a, b = _run(runs, confirmed), _run(runs, confirmed, 0.03)
    runs.set_reproducibility(a.run_id, RunReproducibilityEvidence(evidence_status="complete", dataset_sha256="a" * 64, split_fingerprint="d" * 64))
    runs.set_reproducibility(b.run_id, RunReproducibilityEvidence(evidence_status="complete", dataset_sha256="b" * 64, split_fingerprint="d" * 64))
    comparison = ExperimentHistoryService(runs, artifacts).compare(a.run_id, b.run_id)
    assert comparison.comparability.status == "not_comparable"
    assert comparison.result_comparison.score_delta is None


def test_old_run_without_plan_remains_visible(tmp_path) -> None:
    runs = PersistentRunStore(tmp_path / "runs")
    record = runs.create_run(experiment_id="legacy")
    runs.set_result(record.run_id, make_result())
    item = ExperimentHistoryService(runs, PersistentEvaluationArtifactStore(tmp_path / "runs")).list_history().items[0]
    assert item.experiment_name == "legacy"
    assert item.plan_id is None
    assert item.dataset_id is None


def test_design_snapshot_restores_exact_agent_session_for_run(tmp_path) -> None:
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    sessions = AgentSessionStore(tmp_path / "agent")
    rounds = AgentRoundStore(tmp_path / "agent")
    confirmed = _confirmed(tmp_path)
    record = _run(runs, confirmed, execution_mode="agent_optimization")
    agent_goal = goal().model_copy(update={"optimization_template": "deployment"})
    agent_authorization = authorization(agent_goal).model_copy(update={"confirmed_plan_id": confirmed.plan_id})
    session = AgentSession(
        confirmed_plan_id=confirmed.plan_id,
        goal=agent_goal,
        authorization=agent_authorization,
    )
    sessions.save(session.session_id, session)
    rounds.save("round-exact", AgentRound(
        round_id="round-exact",
        session_id=session.session_id,
        round_number=1,
        round_objective="建立基线",
        run_id=record.run_id,
    ))

    snapshot = ExperimentHistoryService(runs, artifacts, sessions, rounds).build_design_snapshot(record.run_id)

    assert snapshot.available is True
    assert snapshot.read_only is True
    assert snapshot.agent_match == "exact_run"
    assert snapshot.agent_session.session_id == session.session_id
    assert snapshot.confirmed_plan.plan_id == confirmed.plan_id


def test_design_snapshot_uses_plan_fallback_and_marks_limitation(tmp_path) -> None:
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    sessions = AgentSessionStore(tmp_path / "agent")
    rounds = AgentRoundStore(tmp_path / "agent")
    confirmed = _confirmed(tmp_path)
    record = _run(runs, confirmed, execution_mode="agent_optimization")
    agent_goal = goal()
    agent_authorization = authorization(agent_goal).model_copy(update={"confirmed_plan_id": confirmed.plan_id})
    session = AgentSession(confirmed_plan_id=confirmed.plan_id, goal=agent_goal, authorization=agent_authorization)
    sessions.save(session.session_id, session)

    snapshot = ExperimentHistoryService(runs, artifacts, sessions, rounds).build_design_snapshot(record.run_id)

    assert snapshot.agent_match == "plan_fallback"
    assert any("最近会话" in item for item in snapshot.limitations)


def test_design_snapshot_degrades_for_legacy_run_and_missing_run(tmp_path) -> None:
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    service = ExperimentHistoryService(
        runs,
        artifacts,
        AgentSessionStore(tmp_path / "agent"),
        AgentRoundStore(tmp_path / "agent"),
    )
    record = runs.create_run(experiment_id="legacy")

    snapshot = service.build_design_snapshot(record.run_id)

    assert snapshot.available is False
    assert snapshot.experiment_plan is None
    assert snapshot.limitations
    assert service.build_design_snapshot("missing-run") is None


def test_design_snapshot_recovers_confirmed_plan_from_persisted_revision(tmp_path) -> None:
    plans = ConfirmedPlanStore(PersistentConfirmedPlanStore(tmp_path / "plans"))
    summary, request = make_classification_summary(), make_request("hybrid")
    preview = plans.register_preview(
        build_plan_preview_v2(summary, request), request,
        resolve_preview_constraints(summary, request),
    )
    confirmed = plans.confirm(preview.plan_id, PlanConfirmRequest(revision=1))
    runs = PersistentRunStore(tmp_path / "runs")
    record = runs.create_run(
        experiment_id=confirmed.experiment_plan.experiment_name,
        plan_id=confirmed.plan_id,
        plan_revision=confirmed.revision,
        confirmed_at=confirmed.confirmed_at,
        experiment_plan_snapshot=confirmed.experiment_plan,
    )
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    service = ExperimentHistoryService(runs, artifacts, plan_store=plans)

    snapshot = service.build_design_snapshot(record.run_id)
    manifest = service.build_manifest(record.run_id)

    assert snapshot.available is True
    assert snapshot.confirmed_plan.plan_id == confirmed.plan_id
    assert not any("未保存已确认方案" in item for item in snapshot.limitations)
    assert manifest.field_decisions
    assert not any("未保存已确认方案" in item for item in manifest.limitations)


def test_history_filter_sort_and_pagination_are_backend_owned(tmp_path) -> None:
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    confirmed = _confirmed(tmp_path)
    _run(runs, confirmed)
    response = ExperimentHistoryService(runs, artifacts).list_history(
        query=confirmed.experiment_plan.experiment_name,
        status="completed",
        page=1,
        page_size=1,
    )
    assert response.total == 1
    assert response.page == 1
    assert response.page_size == 1
    assert response.items[0].best_model_display_name


def test_reproducibility_manifest_contains_config_not_raw_rows(tmp_path) -> None:
    runs = PersistentRunStore(tmp_path / "runs")
    artifacts = PersistentEvaluationArtifactStore(tmp_path / "runs")
    record = _run(runs, _confirmed(tmp_path))
    manifest = ExperimentHistoryService(runs, artifacts).build_manifest(record.run_id)
    payload = manifest.model_dump(mode="json")
    assert payload["plan_id"]
    assert payload["experiment_plan"]["target_column"] == "target"
    assert "preview" not in payload
    assert "python" in payload["runtime_environment"]
    assert payload["dataset_sha256"] is None
    assert payload["limitations"]
