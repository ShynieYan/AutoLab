from pathlib import Path

import numpy as np
import pandas as pd

from app.agent.class_imbalance import CLASS_WEIGHT_MODELS, propose_oof_threshold, supports_class_weight
from app.agent.schemas import PermissionEnvelope
from app.automl.runner import run_config_with_artifacts
from app.planner.plan_validator import validate_plan
from tests.agent.test_real_engine_e2e import _service_for_dataset
from tests.automl.test_runner_evaluation_integration import _classification_config


def _write_imbalanced(path: Path) -> None:
    rng = np.random.default_rng(2401)
    majority = rng.normal(0, 1, 90)
    minority = rng.normal(0.35, 1, 10)
    x1 = np.concatenate([majority, minority])
    pd.DataFrame({"x1": x1, "x2": rng.normal(size=100), "target": [0] * 90 + [1] * 10}).to_csv(path, index=False)


def test_imbalanced_data_triggers_real_class_weight_delta_and_engine(tmp_path: Path) -> None:
    csv_path = tmp_path / "imbalanced.csv"
    _write_imbalanced(csv_path)
    service, runs, _artifacts, confirmed, request = _service_for_dataset(
        tmp_path, csv_path, "macro_f1", "quick", ["logistic_regression"],
    )
    request.goal = request.goal.model_copy(update={"optimization_template": "minority"})
    request.permission_envelope = PermissionEnvelope(
        mutable_fields=["class_imbalance"],
        allowed_actions=["establish_baseline", "set_class_weight_policy", "tune_decision_threshold"],
    )
    detail = service.run_multi_round(service.create_session(request).session_id)
    second = detail.rounds[1]
    action = next(item for item in detail.actions if item.round_id == second.round_id)
    candidate = next(item for item in detail.candidate_plans if item.round_id == second.round_id)
    delta = candidate.plan_deltas[0]
    assert action.action_type == "set_class_weight_policy"
    assert delta.operation_type == "set_class_weight_policy"
    assert delta.before is None and delta.after == "balanced"
    assert delta.target_class_label == "1"
    assert delta.authorization_result == "allowed"
    assert delta.validator_result == "passed"
    assert delta.compiler_result == "passed"
    model = candidate.plan.models.included[0]
    assert model.class_weight_policy == "balanced"
    trial = runs.get_run(second.run_id).result.metrics["logistic_regression"]["trials"][0]
    assert trial["class_weight_policy"] == "balanced"
    assert candidate.plan.target_column == confirmed.experiment_plan.target_column
    assert candidate.plan.group_column == confirmed.experiment_plan.group_column
    assert candidate.plan.metric == confirmed.experiment_plan.metric
    assert candidate.plan.validation == confirmed.experiment_plan.validation


def test_rejected_class_weight_candidate_can_continue_to_real_threshold_round(tmp_path: Path) -> None:
    """Minority exploration continues from validated OOF evidence, not stale best."""
    csv_path = tmp_path / "minority_chain.csv"
    _write_imbalanced(csv_path)
    service, runs, _artifacts, _confirmed, request = _service_for_dataset(
        tmp_path, csv_path, "macro_f1", "quick", ["logistic_regression"],
    )
    request.goal = request.goal.model_copy(update={"optimization_template": "minority"})
    request.budget = request.budget.model_copy(update={"max_rounds": 3})
    request.permission_envelope = PermissionEnvelope(
        mutable_fields=["class_imbalance"],
        allowed_actions=["establish_baseline", "set_class_weight_policy", "tune_decision_threshold"],
    )

    detail = service.run_multi_round(service.create_session(request).session_id)

    actions = [next(item for item in detail.actions if item.round_id == round_value.round_id) for round_value in detail.rounds]
    assert [item.action_type for item in actions] == [
        "establish_baseline", "set_class_weight_policy", "tune_decision_threshold",
    ]
    threshold_round = detail.rounds[2]
    threshold_candidate = next(item for item in detail.candidate_plans if item.round_id == threshold_round.round_id)
    threshold_delta = threshold_candidate.plan_deltas[0]
    assert threshold_delta.operation_type == "tune_decision_threshold"
    assert threshold_delta.before == .5
    assert threshold_delta.after != threshold_delta.before
    assert "oof_precision_recall_curve" in threshold_delta.evidence_refs
    threshold_trial = runs.get_run(threshold_round.run_id).result.metrics["logistic_regression"]["trials"][0]
    assert threshold_trial["class_weight_policy"] == "balanced"
    assert threshold_trial["decision_threshold"] == threshold_delta.after


def test_class_weight_whitelist_and_unsupported_validator(tmp_path: Path) -> None:
    assert CLASS_WEIGHT_MODELS == {"logistic_regression", "svm", "decision_tree_classifier", "random_forest"}
    assert supports_class_weight("random_forest")
    assert not supports_class_weight("knn_classifier")
    csv_path = tmp_path / "unsupported.csv"
    _write_imbalanced(csv_path)
    _service, _runs, _artifacts, confirmed, _request = _service_for_dataset(
        tmp_path, csv_path, "macro_f1", "quick", ["knn_classifier"],
    )
    model = confirmed.experiment_plan.models.included[0].model_copy(update={"class_weight_policy": "balanced"})
    invalid = confirmed.experiment_plan.model_copy(update={"models": confirmed.experiment_plan.models.model_copy(update={"included": [model]})})
    result = validate_plan(invalid)
    assert not result.summary.can_compile
    assert any(item.code == "class_weight_policy_unsupported" and "不支持类别权重" in item.message for item in result.hard_errors)


def test_threshold_proposal_uses_oof_artifact_and_records_tradeoff(tmp_path: Path) -> None:
    csv_path = tmp_path / "threshold_source.csv"
    _write_imbalanced(csv_path)
    config = _classification_config(csv_path, ["logistic_regression"])
    bundle = run_config_with_artifacts(config, tmp_path / "threshold_source.yaml")
    artifact = bundle.artifacts["logistic_regression"]
    proposal = propose_oof_threshold(artifact, "logistic_regression")
    assert proposal is not None
    assert proposal["before_threshold"] == .5
    assert proposal["after_threshold"] != proposal["before_threshold"]
    assert proposal["target_class_label"] == "1"
    assert proposal["after_recall"] >= proposal["before_recall"]
    assert "oof_precision_recall_curve" in proposal["evidence_refs"]
    assert "Precision" in proposal["risk"]


def test_engine_applies_fixed_threshold_to_validation_folds(tmp_path: Path) -> None:
    csv_path = tmp_path / "threshold_engine.csv"
    _write_imbalanced(csv_path)
    config = _classification_config(csv_path, ["logistic_regression"])
    config.models[0].decision_threshold = .2
    config.models[0].threshold_target_label = "1"
    result = run_config_with_artifacts(config, tmp_path / "threshold_engine.yaml").result
    trial = result.metrics["logistic_regression"]["trials"][0]
    assert trial["decision_threshold"] == .2
    assert trial["threshold_target_label"] == "1"
    assert any("Applied OOF-derived decision threshold" in line for line in result.logs)
