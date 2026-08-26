from pathlib import Path
from datetime import datetime
from typing import Optional, Union

from app.automl.config_schema import ExperimentRunResult
from app.automl.engine import run_experiment_with_artifacts
from app.evaluation.store import (
    ArtifactStoreFailure,
    InMemoryEvaluationArtifactStore,
    default_evaluation_artifact_store,
)
from app.planner.plan_compiler import compile_plan, render_experiment_yaml
from app.planner.plan_validator import validate_plan
from app.planner.schemas import ExperimentPlan, ValidationResult
from app.run.schemas import ConfirmedPlan, ExperimentMetadata, RunStatus
from app.setup.schemas import ConfirmedPlan as SetupConfirmedPlan
from app.run.store import InMemoryRunStore, default_run_store
from app.delivery.reproducibility import build_run_evidence


def start_run(
    confirmed_plan: Union[ConfirmedPlan, ExperimentPlan],
    store: InMemoryRunStore = default_run_store,
    artifact_store: InMemoryEvaluationArtifactStore = default_evaluation_artifact_store,
    plan_id: Optional[str] = None,
    plan_revision: Optional[int] = None,
    control_mode: Optional[str] = None,
    execution_mode: Optional[str] = None,
    confirmed_at: Optional[datetime] = None,
    confirmed_plan_snapshot: Optional[SetupConfirmedPlan] = None,
    reproduction_of_run_id: Optional[str] = None,
) -> ExperimentRunResult:
    confirmed = _coerce_confirmed_plan(confirmed_plan)
    plan = confirmed.plan
    record = store.create_run(
        experiment_id=plan.experiment_name,
        plan_id=plan_id,
        plan_revision=plan_revision,
        control_mode=control_mode,
        execution_mode=execution_mode,
        confirmed_at=confirmed_at,
        confirmed_plan_snapshot=confirmed_plan_snapshot,
        experiment_plan_snapshot=plan,
        experiment_metadata=ExperimentMetadata(
            dataset_id=plan.dataset_id,
            task_type=plan.task.task_type,
            target=plan.target_column,
            group=plan.group_column,
            metric=plan.metric.primary,
            validation=plan.validation.strategy,
            models=[model.id for model in plan.models.included],
            search_budget=plan.trial_budget,
        ),
        reproduction_of_run_id=reproduction_of_run_id,
    )
    store.set_status(record.run_id, RunStatus.RUNNING, "Run started.")

    try:
        validation = validate_plan(plan)
        store.set_validation(record.run_id, validation)
        if not validation.summary.can_compile:
            result = _failed_result(
                experiment_id=plan.experiment_name,
                logs=[
                    "Plan validation failed.",
                    *_validation_messages(validation),
                ],
            )
            store.set_result(record.run_id, result)
            return result

        compile_result = compile_plan(plan, validation)
        store.set_compile_feedback(record.run_id, compile_result.feedback)
        _append_compile_feedback_logs(record.run_id, compile_result.feedback, store)
        yaml_text = render_experiment_yaml(compile_result.config)
        experiment_yaml_path = _write_experiment_yaml(
            store.run_dir(record.run_id),
            yaml_text,
        )
        store.set_experiment_yaml_path(record.run_id, experiment_yaml_path)
        store.set_reproducibility(record.run_id, build_run_evidence(plan, compile_result.config, yaml_text))
        # Lazy import avoids a package initialization cycle when Lineage is queried directly.
        from app.delivery.lineage import LineageService
        LineageService(store).record_run(record.run_id)

        bundle = run_experiment_with_artifacts(str(experiment_yaml_path))
        store.set_result(record.run_id, bundle.result)
        _save_artifacts_safely(record.run_id, bundle.artifacts, bundle.artifact_failures, artifact_store, bundle.comparison_summary)
        from app.delivery.schemas import EntityReference
        lineage = LineageService(store)
        for model_id in bundle.artifacts:
            lineage._edge(
                EntityReference(entity_type="run", entity_id=record.run_id),
                EntityReference(entity_type="evaluation", entity_id=f"{record.run_id}:{model_id}"),
                "evaluated_by", "Evaluation Artifact Store",
            )
        return bundle.result
    except Exception as exc:
        error = str(exc)
        store.set_failed(record.run_id, error)
        return _failed_result(
            experiment_id=plan.experiment_name,
            logs=["Run failed.", error],
        )


def _coerce_confirmed_plan(confirmed_plan: Union[ConfirmedPlan, ExperimentPlan]) -> ConfirmedPlan:
    if isinstance(confirmed_plan, ConfirmedPlan):
        return confirmed_plan
    if isinstance(confirmed_plan, ExperimentPlan):
        return ConfirmedPlan(plan=confirmed_plan)
    return ConfirmedPlan.model_validate(confirmed_plan)


def _write_experiment_yaml(run_dir: Path, yaml_preview: str) -> Path:
    config_dir = run_dir / "configs"
    config_dir.mkdir(parents=True, exist_ok=True)
    path = config_dir / "experiment.yaml"
    path.write_text(yaml_preview, encoding="utf-8")
    return path


def _failed_result(experiment_id: str, logs: list[str]) -> ExperimentRunResult:
    return ExperimentRunResult(
        status="failed",
        experiment_id=experiment_id,
        best_model=None,
        ranking=[],
        metrics={},
        failed_models=[],
        logs=logs,
    )


def _validation_messages(validation: ValidationResult) -> list[str]:
    return [
        f"{issue.code}: {issue.message}"
        for issue in validation.hard_errors
    ]


def _append_compile_feedback_logs(run_id: str, feedback, store: InMemoryRunStore) -> None:
    for model in feedback.filtered_models:
        store.set_status(
            run_id,
            RunStatus.RUNNING,
            f"Compiler filtered model: {model.id} - {model.reason_code}",
        )
    for adjustment in feedback.validation_adjustments:
        store.set_status(
            run_id,
            RunStatus.RUNNING,
            f"Compiler adjusted {adjustment.field}: {adjustment.original_value} -> {adjustment.compiled_value}",
        )


def _save_artifacts_safely(run_id: str, artifacts, failures, artifact_store, comparison_summary=None) -> None:
    try:
        if comparison_summary is not None:
            comparison_summary = comparison_summary.model_copy(update={"run_id": run_id})
        artifact_store.save_run_artifacts(run_id, artifacts, failures, comparison_summary)
    except Exception as exc:
        try:
            artifact_store.record_store_failure(ArtifactStoreFailure(
                run_id=run_id,
                message=f"Run-level Artifact Store write failed: {exc}",
            ))
        except Exception:
            # This secondary diagnostic path must not change the already saved result.
            pass
