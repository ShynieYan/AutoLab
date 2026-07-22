from types import SimpleNamespace

from app.agent.multi_objective import classification_objective_metrics
from app.agent.schemas import CandidateReference, DatasetRef, ExperimentGoal, GoalObjective
from app.agent.service import AgentService
from app.evaluation.classification import calculate_classification_evaluation
from app.evaluation.schemas import EvaluationArtifact, PlotSampleMetadata, PredictionCoverage, RegressionEvaluation


def _artifact(y_true, y_pred, positive_label=None):
    classification, warnings = calculate_classification_evaluation(
        y_true, y_pred, "binary_classification", positive_label=positive_label,
    )
    return EvaluationArtifact(
        model_id="model", task_type="binary_classification", validation_strategy="stratified_kfold",
        primary_metric="macro_f1", prediction_coverage=PredictionCoverage(
            original_count=len(y_true), predicted_count=len(y_pred), missing_count=0,
            duplicate_count=0, complete_oof=True,
        ), classification=classification, warnings=warnings,
    )


def _session(template="performance"):
    goal = ExperimentGoal(
        optimization_template=template,
        dataset_ref=DatasetRef(dataset_id="dataset", target="target"),
        objectives=[GoalObjective(
            objective_id="primary", metric="macro_f1", operator="maximize",
            priority="primary", reason="test",
        )],
    )
    return SimpleNamespace(goal=goal, current_best_ref=None)


def _ref(score, minority, worst=None, cv=.02, flash=100, artifact=True, round_id="r1"):
    return CandidateReference(
        session_id="session", round_id=round_id, dataset_ref=DatasetRef(dataset_id="dataset", target="target"),
        plan_id=f"plan-{round_id}", run_id=f"run-{round_id}", model_id=f"model-{round_id}",
        artifact_id=f"artifact-{round_id}" if artifact else None, metric="macro_f1", metric_direction="maximize",
        validation="stratified_kfold", primary_score=score, cv_std=cv,
        resource_metrics={"flash_kb": flash, "flash_satisfied": True, "flash_constraint_enabled": True},
        objective_metrics={"evidence_status": "available", "minority_recall": minority,
                           "minority_class_label": "rare", "worst_class_recall": worst if worst is not None else minority,
                           "worst_class_label": "rare"}, required_objectives_satisfied=True,
    )


def test_minority_and_worst_class_recall_are_label_aware() -> None:
    artifact = _artifact(["common"] * 8 + ["rare"] * 2, ["common"] * 8 + ["rare", "common"])
    metrics = classification_objective_metrics(artifact)
    assert metrics["minority_class_label"] == "rare"
    assert metrics["minority_recall"] == .5
    assert metrics["worst_class_label"] == "rare"
    assert metrics["worst_class_recall"] == .5
    assert "positive_class_recall" not in metrics


def test_explicit_positive_class_recall_is_not_guessed() -> None:
    metrics = classification_objective_metrics(_artifact([0, 0, 0, 1], [0, 0, 1, 1], positive_label=1))
    assert metrics["positive_class_label"] == "1"
    assert metrics["positive_class_recall"] == 1.0


def test_primary_improvement_cannot_override_minority_guardrail() -> None:
    service = AgentService()
    session = _session("minority")
    current = _ref(.80, .78)
    session.current_best_ref = current.model_copy(update={"reference_type": "current_best"})
    comparison = service._compare(session, _ref(.84, .62, round_id="r2"))
    assert comparison.promotion_decision == "keep_current"
    assert any(item.guardrail_id == "minority_recall" and item.status == "violated" for item in comparison.guardrails)
    assert any("少数类" in reason for reason in comparison.reasons)


def test_stability_template_blocks_cv_worsening() -> None:
    service = AgentService()
    session = _session("stability")
    session.current_best_ref = _ref(.80, .8, cv=.01).model_copy(update={"reference_type": "current_best"})
    comparison = service._compare(session, _ref(.84, .8, cv=.08, round_id="r2"))
    assert comparison.promotion_decision == "keep_current"
    assert any(item.guardrail_id == "cv_stability" and item.status == "violated" for item in comparison.guardrails)


def test_deployment_template_keeps_smaller_tolerance_band_candidate() -> None:
    service = AgentService()
    session = _session("deployment")
    session.current_best_ref = _ref(.800, .8, flash=120).model_copy(update={"reference_type": "current_best"})
    comparison = service._compare(session, _ref(.799, .8, flash=40, round_id="r2"))
    assert comparison.promotion_decision == "promote"
    assert comparison.deployment_friendly is True


def test_missing_and_unsupported_evidence_never_become_satisfied() -> None:
    service = AgentService()
    session = _session("minority")
    session.current_best_ref = _ref(.80, .8).model_copy(update={"reference_type": "current_best"})
    candidate = _ref(.82, .8, artifact=False, round_id="r2").model_copy(update={"objective_metrics": {"evidence_status": "unsupported"}})
    comparison = service._compare(session, candidate)
    assert any(item.guardrail_id == "evaluation_artifact" and item.status == "evidence_missing" for item in comparison.guardrails)
    assert any(item.guardrail_id == "minority_recall" and item.status == "unsupported" for item in comparison.guardrails)
    regression = EvaluationArtifact(
        model_id="ridge", task_type="regression", validation_strategy="kfold", primary_metric="rmse",
        prediction_coverage=PredictionCoverage(original_count=1, predicted_count=1, missing_count=0, duplicate_count=0, complete_oof=True),
        regression=RegressionEvaluation(rmse=1, points=[], sample_metadata=PlotSampleMetadata(sampled=False, original_count=0, display_count=0)),
    )
    assert classification_objective_metrics(regression)["evidence_status"] == "unsupported"


def test_performance_template_keeps_primary_metric_core() -> None:
    service = AgentService()
    session = _session("performance")
    session.current_best_ref = _ref(.80, .8, cv=.01, flash=30).model_copy(update={"reference_type": "current_best"})
    comparison = service._compare(session, _ref(.82, .7, cv=.09, flash=200, round_id="r2"))
    assert comparison.promotion_decision == "promote"


def test_pareto_summary_selects_four_deterministic_candidates() -> None:
    service = AgentService()
    session = _session("performance")
    rounds = [SimpleNamespace(candidate_ref=_ref(.83, .65, cv=.03, flash=50, round_id="r1")),
              SimpleNamespace(candidate_ref=_ref(.81, .88, cv=.01, flash=20, round_id="r2"))]
    summary = {item.category: item for item in service._pareto_summary(session, rounds)}
    assert summary["performance"].round_id == "r1"
    assert summary["stability"].round_id == "r2"
    assert summary["deployment"].round_id == "r2"
    assert summary["minority"].round_id == "r2"
