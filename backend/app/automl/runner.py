import time
import pickle
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Union

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, OneHotEncoder, StandardScaler

from app.automl.config_schema import ExperimentConfig, ExperimentRunResult, FailedModelItem, ModelRankingItem
from app.automl.execution_bundle import ArtifactGenerationFailure, ExperimentExecutionBundle
from app.automl.evaluator import evaluate_classification, evaluate_regression
from app.automl.model_registry import UnsupportedModelError, build_model
from app.automl.search_space import iter_param_grid
from app.automl.validation import build_splitter
from app.evaluation.collector import OOFPredictionCollector
from app.evaluation.comparison import build_model_comparison
from app.evaluation.diagnostics import build_best_model_diagnostics
from app.evaluation.schemas import EvaluationArtifact, EvaluationWarning, LearningCurveArtifact, OOFPredictionData, PermutationImportanceArtifact
from app.evaluation.service import build_evaluation_artifact
from app.dataset.loader import load_dataset


@dataclass
class _ScoreExtraction:
    values: Optional[Any] = None
    source: Optional[str] = None
    class_order: Optional[list[Any]] = None
    warnings: list[EvaluationWarning] = field(default_factory=list)


@dataclass
class _ModelSearchExecution:
    model_result: dict
    best_trial_id: int
    best_oof: OOFPredictionData
    score_source: Optional[str]
    score_warnings: list[EvaluationWarning]
    best_flash_kb: int


INFERENCE_WARMUP_RUNS = 5
INFERENCE_BENCHMARK_REPEATS = 50


def run_config(config: ExperimentConfig, config_path: Union[str, Path]) -> ExperimentRunResult:
    return run_config_with_artifacts(config, config_path).result


def run_config_with_artifacts(config: ExperimentConfig, config_path: Union[str, Path]) -> ExperimentExecutionBundle:
    logs: list[str] = ["Loaded experiment.yaml"]
    dataset_path = _resolve_dataset_path(config, Path(config_path))
    frame = load_dataset(dataset_path)
    logs.append(f"Loaded dataset: {dataset_path}")
    deployment_report = _build_deployment_report(config)
    if config.resource_constraints.ram_limit_enabled:
        raise ValueError("Device runtime RAM hard limits are not executable in P1.6.")
    if config.resource_constraints.flash_limit_enabled:
        logs.append(f"Deployment Flash limit: {config.resource_constraints.flash_limit_kb} KB")
    logs.append("Deployment RAM measurement is unavailable in P1.6 and is not used as an execution constraint.")

    required_columns = [config.data.target, *config.data.features]
    group_validation = config.validation.strategy in {"group_k_fold", "leave_one_group_out"}
    if group_validation and config.validation.group_column:
        required_columns.append(config.validation.group_column)
    missing_columns = [column for column in required_columns if column not in frame.columns]
    if missing_columns:
        raise ValueError(f"Dataset is missing configured columns: {missing_columns}")

    feature_columns = list(config.data.features)
    if group_validation and config.validation.group_column in feature_columns:
        feature_columns.remove(config.validation.group_column)
        logs.append(f"Excluded validation Group column from model features: {config.validation.group_column}")
    if not feature_columns:
        raise ValueError("分组字段不能作为模型特征；移除 Group 后没有可训练特征。")
    X = frame[feature_columns]
    raw_y = frame[config.data.target]
    label_encoder: Optional[LabelEncoder] = None
    if config.task.type == "classification":
        label_encoder = LabelEncoder()
        y = pd.Series(label_encoder.fit_transform(raw_y), index=raw_y.index, name=raw_y.name)
        logs.append(f"Encoded classification target into {len(label_encoder.classes_)} stable classes")
    else:
        y = raw_y
    groups = frame[config.validation.group_column] if group_validation and config.validation.group_column else None
    validation_warnings: list[str] = []
    if config.validation.strategy == "leave_one_group_out":
        _validate_leave_one_group_out(config, raw_y, groups, validation_warnings)
    build_splitter(config)
    preprocessor = _build_preprocessor(X)
    global_class_order = _stable_python_values(label_encoder.classes_) if label_encoder is not None else None

    ranking: list[ModelRankingItem] = []
    metrics: dict[str, dict] = {"_deployment_constraints": deployment_report}
    if config.validation.strategy == "leave_one_group_out":
        metrics["_validation"] = {
            "strategy": "leave_one_group_out",
            "display_name": "留一组交叉验证 / Leave-One-Group-Out",
            "group_column": config.validation.group_column,
            "fold_count": int(groups.nunique(dropna=False)) if groups is not None else 0,
            "warnings": validation_warnings,
        }
        logs.append(
            f"Leave-One-Group-Out validation: {metrics['_validation']['fold_count']} folds; "
            "each group is used once as validation data"
        )
        logs.extend(validation_warnings)
    if label_encoder is not None:
        metrics["_label_mapping"] = {
            "encoded_to_original": {str(index): _python_value(label) for index, label in enumerate(label_encoder.classes_)}
        }
    failed_models: list[FailedModelItem] = []
    artifacts: dict[str, EvaluationArtifact] = {}
    artifact_failures: list[ArtifactGenerationFailure] = []
    global_best_candidate: Optional[tuple[str, _ModelSearchExecution]] = None
    reverse = config.metric.direction == "maximize"

    for model_config in config.models:
        if not model_config.enabled:
            logs.append(f"Skipped disabled model: {model_config.id}")
            continue
        if model_config.trial_quota == 0:
            logs.append(f"Skipped model with zero trial quota: {model_config.id}")
            metrics[model_config.id] = {
                "trials": [], "allocated_trials": 0, "actual_trials": 0,
                "trial_allocation_reason": "No trial budget was allocated to this model.",
            }
            continue

        logs.append(f"Started model: {model_config.id}")
        started_at = time.perf_counter()
        try:
            execution = _run_model_grid_search_with_oof(
                config, model_config.id, X, y, groups, preprocessor, logs, global_class_order, label_encoder
            )
            search_evaluation_time_sec = time.perf_counter() - started_at
            model_result = execution.model_result
            model_result["validation_fold_count"] = int(groups.nunique(dropna=False)) if config.validation.strategy == "leave_one_group_out" and groups is not None else (config.validation.n_splits or 5)
            model_result["model_training_fits"] = model_result["actual_trials"] * model_result["validation_fold_count"]
            model_result["flash_kb"] = execution.best_flash_kb
            fit_time_sec = float(model_result["training_time_sec"])
            model_result["search_evaluation_time_sec"] = search_evaluation_time_sec
            inference_benchmark = _benchmark_model_inference(
                config, model_config.id, model_result["best_params"], X, y, preprocessor
            )
            model_result["inference_benchmark"] = inference_benchmark
            metrics[model_config.id] = model_result
            flash_allowed = not (
                config.resource_constraints.flash_limit_enabled
                and config.resource_constraints.flash_limit_kb is not None
                and execution.best_flash_kb > config.resource_constraints.flash_limit_kb
            )
            deployment_report["flash_evaluations"][model_config.id] = {
                "actual_flash_kb": execution.best_flash_kb,
                "limit_kb": config.resource_constraints.flash_limit_kb,
                "satisfied": flash_allowed,
                "measurement": "serialized_deployment_bundle",
            }
            if not flash_allowed:
                model_result["deployment_status"] = "flash_limit_exceeded"
                model_result["filter_reason"] = (
                    f"Actual Flash usage {execution.best_flash_kb} KB exceeds deployment limit "
                    f"{config.resource_constraints.flash_limit_kb} KB."
                )
                logs.append(
                    f"Excluded model from ranking: {model_config.id}, actual Flash usage "
                    f"{execution.best_flash_kb} KB exceeds {config.resource_constraints.flash_limit_kb} KB"
                )
            ranking.append(
                ModelRankingItem(
                    rank=0,
                    model_id=model_config.id,
                    score=model_result["best_score"],
                    metric=config.metric.primary,
                    best_params=model_result["best_params"],
                    fit_time_sec=round(fit_time_sec, 6),
                )
            )
            artifact = _build_artifact_safely(
                config,
                model_config.id,
                execution,
                detail_level="light",
                failures=artifact_failures,
                fit_time_sec=fit_time_sec,
                search_evaluation_time_sec=search_evaluation_time_sec,
                inference_benchmark=inference_benchmark,
            )
            if artifact is not None:
                artifacts[model_config.id] = artifact
            if global_best_candidate is None or _is_better_score(
                model_result["best_score"],
                global_best_candidate[1].model_result["best_score"],
                reverse,
            ):
                global_best_candidate = (model_config.id, execution)
            logs.append(f"Completed model: {model_config.id}")
            del execution
        except UnsupportedModelError:
            raise
        except Exception as exc:
            error = str(exc)
            failed_models.append(FailedModelItem(model_id=model_config.id, error=error))
            logs.append(f"Failed model: {model_config.id}: {error}")

    ranking.sort(key=lambda item: item.score, reverse=reverse)
    ranked = [
        item.model_copy(update={"rank": rank})
        for rank, item in enumerate(ranking, start=1)
    ]
    best_model = ranked[0].model_id if ranked else None
    status = "completed" if ranked else "failed"
    logs.append(f"Best model: {best_model}")

    # Delivery fitting happens after CV ranking and can never change that ranking.
    if global_best_candidate is not None and global_best_candidate[0] == best_model:
        try:
            final_artifact = _fit_and_store_final_model(
                config, Path(config_path), best_model, global_best_candidate[1],
                X, y, preprocessor, label_encoder,
            )
            metrics["_final_model_artifact"] = final_artifact
            deployment_report["final_bundle_flash"] = {
                "model_id": best_model,
                "actual_flash_kb": final_artifact["flash_kb"],
                "measurement": "serialized_final_deployment_bundle",
                "satisfied": not config.resource_constraints.flash_limit_enabled
                    or config.resource_constraints.flash_limit_kb is None
                    or final_artifact["flash_kb"] <= config.resource_constraints.flash_limit_kb,
            }
            logs.append(f"Final delivery model fitted: {best_model}")
        except Exception as exc:
            metrics["_final_model_artifact"] = {"status": "failed", "model_id": best_model, "error": str(exc)}
            logs.append(f"Final delivery model unavailable: {exc}")

    result = ExperimentRunResult(
        status=status,
        experiment_id=config.experiment.name,
        best_model=best_model,
        ranking=ranked,
        metrics=metrics,
        failed_models=failed_models,
        logs=logs,
    )
    if global_best_candidate is not None and global_best_candidate[0] == best_model:
        model_id, execution = global_best_candidate
        learning_curve, permutation_importance = _build_diagnostics_safely(
            config=config,
            model_id=model_id,
            best_params=execution.model_result["best_params"],
            X=X,
            y=y,
            groups=groups,
            preprocessor=preprocessor,
            label_encoder=label_encoder,
        )
        logs.append(
            f"Best model diagnostics: learning_curve={learning_curve.status}, "
            f"permutation_importance={permutation_importance.status}"
        )
        full_artifact = _build_artifact_safely(
            config,
            model_id,
            execution,
            detail_level="full",
            failures=artifact_failures,
            fit_time_sec=next((item.fit_time_sec for item in ranked if item.model_id == model_id), None),
            search_evaluation_time_sec=execution.model_result.get("search_evaluation_time_sec"),
            inference_benchmark=execution.model_result.get("inference_benchmark"),
            learning_curve=learning_curve,
            permutation_importance=permutation_importance,
        )
        if full_artifact is not None:
            artifacts[model_id] = full_artifact
    try:
        comparison_summary = build_model_comparison(
            result, config.task.type, config.metric.direction, artifacts,
            config.metric.primary, artifact_failures,
        )
    except Exception as exc:
        comparison_summary = None
        logs.append(f"Model comparison summary unavailable: {exc}")
    return ExperimentExecutionBundle(
        result=result,
        artifacts=artifacts,
        comparison_summary=comparison_summary,
        artifact_failures=artifact_failures,
    )


def _fit_and_store_final_model(config, config_path, model_id, execution, X, y, preprocessor, label_encoder):
    model = build_model(model_id, config.task.type, params=execution.model_result["best_params"], random_seed=config.experiment.random_seed)
    pipeline = Pipeline(steps=[("preprocess", clone(preprocessor)), ("model", model)])
    pipeline.fit(X, y)
    bundle = {"pipeline": pipeline, "target_label_encoder": label_encoder}
    payload = pickle.dumps(bundle)
    run_dir = config_path.parent.parent
    artifact_dir = run_dir / "model_artifacts" / model_id
    artifact_dir.mkdir(parents=True, exist_ok=True)
    model_path = artifact_dir / "model_bundle.pkl"
    temp_model = model_path.with_suffix(".tmp")
    temp_model.write_bytes(payload)
    temp_model.replace(model_path)
    sample = X.head(1)
    encoded_prediction = pipeline.predict(sample)
    prediction = label_encoder.inverse_transform(np.asarray(encoded_prediction, dtype=int)).tolist() if label_encoder is not None else [_python_value(item) for item in encoded_prediction]
    schema = {
        "schema_version": "1.0", "model_id": model_id,
        "features": [{"name": column, "dtype": str(X[column].dtype), "required": True} for column in X.columns],
        "target_name": config.data.target,
        "label_mapping": {str(index): _python_value(label) for index, label in enumerate(label_encoder.classes_)} if label_encoder is not None else {},
        "best_params": execution.model_result["best_params"],
        "sample_input": json.loads(sample.to_json(orient="records")),
        "sample_prediction": prediction,
    }
    schema_path = artifact_dir / "artifact_schema.json"
    temp_schema = schema_path.with_suffix(".tmp")
    temp_schema.write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")
    temp_schema.replace(schema_path)
    return {"status": "available", "model_id": model_id, "path": str(model_path), "schema_path": str(schema_path), "flash_kb": max(1, (len(payload) + 1023) // 1024)}


def _run_model_grid_search(
    config: ExperimentConfig,
    model_id: str,
    X: pd.DataFrame,
    y: pd.Series,
    preprocessor: ColumnTransformer,
    logs: list[str],
) -> dict:
    global_class_order = _stable_python_values(pd.unique(y)) if config.task.type == "classification" else None
    return _run_model_grid_search_with_oof(
        config, model_id, X, y, None, preprocessor, logs, global_class_order
    ).model_result


def _run_model_grid_search_with_oof(
    config: ExperimentConfig,
    model_id: str,
    X: pd.DataFrame,
    y: pd.Series,
    groups: Optional[pd.Series],
    preprocessor: ColumnTransformer,
    logs: list[str],
    global_class_order: Optional[list[Any]],
    label_encoder: Optional[LabelEncoder] = None,
) -> _ModelSearchExecution:
    model_config = next((item for item in config.models if item.id == model_id), None)
    param_grid = iter_param_grid(
        model_id,
        config.task.type,
        config.search_space.budget,
        model_config.parameter_search_space if model_config else None,
    )
    allocated_trials = model_config.trial_quota if model_config else None
    available_combinations = len(param_grid)
    if allocated_trials is not None:
        param_grid = param_grid[:allocated_trials]
        logs.append(
            f"Applied trial quota for {model_id}: allocated={allocated_trials}, "
            f"available_combinations={available_combinations}, actual={len(param_grid)}"
        )
    reverse = config.metric.direction == "maximize"
    best_score = None
    best_params: dict = {}
    best_fold_scores: list[float] = []
    best_trial_id: Optional[int] = None
    best_oof: Optional[OOFPredictionData] = None
    best_score_source: Optional[str] = None
    best_score_warnings: list[EvaluationWarning] = []
    best_flash_kb = 0
    trials = []
    training_time_sec = 0.0

    for trial_index, params in enumerate(param_grid, start=1):
        effective_params = dict(params)
        if model_config and model_config.class_weight_policy:
            effective_params["class_weight"] = model_config.class_weight_policy
        model = build_model(model_id, config.task.type, params=effective_params, random_seed=config.experiment.random_seed)
        pipeline = Pipeline(
            steps=[
                ("preprocess", preprocessor),
                ("model", model),
            ]
        )

        fold_scores: list[float] = []
        collector = OOFPredictionCollector(len(X), global_class_order=global_class_order)
        trial_score_sources: set[str] = set()
        trial_score_warnings: list[EvaluationWarning] = []
        fold_flash_sizes_kb: list[int] = []
        splitter = build_splitter(config)
        for fold_index, (train_index, test_index) in enumerate(splitter.split(X, y, groups), start=1):
            fold_pipeline = clone(pipeline)
            fit_started = time.perf_counter()
            fold_pipeline.fit(X.iloc[train_index], y.iloc[train_index])
            training_time_sec += time.perf_counter() - fit_started
            deployment_bundle = {"pipeline": fold_pipeline, "target_label_encoder": label_encoder}
            fold_flash_sizes_kb.append(max(1, (len(pickle.dumps(deployment_bundle)) + 1023) // 1024))
            predictions = fold_pipeline.predict(X.iloc[test_index])
            score = _evaluate(config, y.iloc[test_index], predictions, label_encoder)
            fold_scores.append(score)
            score_extraction = _ScoreExtraction()
            if config.task.type == "classification":
                try:
                    score_extraction = _extract_classification_score(fold_pipeline, X.iloc[test_index])
                except Exception as exc:
                    score_extraction = _ScoreExtraction(
                        warnings=[EvaluationWarning(
                            code="CLASSIFICATION_SCORE_EXTRACTION_FAILED",
                            message=f"Fold {fold_index} score extraction failed: {exc}",
                        )]
                    )
                trial_score_warnings.extend(score_extraction.warnings)
                if score_extraction.source:
                    trial_score_sources.add(score_extraction.source)
                if model_config and model_config.decision_threshold is not None:
                    threshold_predictions = _apply_decision_threshold(
                        score_extraction, model_config.decision_threshold,
                        model_config.threshold_target_label, label_encoder,
                    )
                    if threshold_predictions is None:
                        trial_score_warnings.append(EvaluationWarning(
                            code="DECISION_THRESHOLD_NOT_APPLIED",
                            message="Configured decision threshold could not be applied to this validation fold.",
                            severity="critical",
                        ))
                    else:
                        predictions = threshold_predictions
                        score = _evaluate(config, y.iloc[test_index], predictions, label_encoder)
                        fold_scores[-1] = score
                        logs.append(
                            f"Applied OOF-derived decision threshold for {model_id}: "
                            f"target_label={model_config.threshold_target_label}, threshold={model_config.decision_threshold}"
                        )
            try:
                collector_true = y.iloc[test_index]
                collector_predictions = predictions
                collector_class_order = score_extraction.class_order
                if label_encoder is not None:
                    collector_true = label_encoder.inverse_transform(np.asarray(collector_true, dtype=int))
                    collector_predictions = label_encoder.inverse_transform(np.asarray(predictions, dtype=int))
                    if collector_class_order is not None:
                        collector_class_order = _stable_python_values(label_encoder.inverse_transform(np.asarray(collector_class_order, dtype=int)))
                collector.add_fold(
                    validation_indices=test_index,
                    y_true=collector_true,
                    y_pred=collector_predictions,
                    fold_index=fold_index,
                    y_score=score_extraction.values,
                    class_order=collector_class_order,
                )
            except (TypeError, ValueError) as exc:
                trial_score_warnings.append(EvaluationWarning(
                    code="CLASSIFICATION_SCORE_ALIGNMENT_FAILED",
                    message=f"Fold {fold_index} score alignment failed: {exc}",
                ))
                collector_true = label_encoder.inverse_transform(np.asarray(y.iloc[test_index], dtype=int)) if label_encoder is not None else y.iloc[test_index]
                collector_predictions = label_encoder.inverse_transform(np.asarray(predictions, dtype=int)) if label_encoder is not None else predictions
                collector.add_fold(
                    validation_indices=test_index,
                    y_true=collector_true,
                    y_pred=collector_predictions,
                    fold_index=fold_index,
                )
            logs.append(
                f"Completed {model_id} trial {trial_index} fold {fold_index}: "
                f"{config.metric.primary}={score:.6f}, params={params}"
            )

        mean_score = sum(fold_scores) / len(fold_scores)
        trial = {
            "trial": trial_index,
            "params": params,
            "fold_scores": fold_scores,
            "mean": mean_score,
            "flash_kb": max(fold_flash_sizes_kb),
            "class_weight_policy": model_config.class_weight_policy if model_config else None,
            "decision_threshold": model_config.decision_threshold if model_config else None,
            "threshold_target_label": model_config.threshold_target_label if model_config else None,
        }
        trials.append(trial)
        trial_oof = collector.finalize()

        if best_score is None or (mean_score > best_score if reverse else mean_score < best_score):
            best_score = mean_score
            best_params = params
            best_fold_scores = fold_scores
            best_trial_id = trial_index
            best_oof = trial_oof
            best_score_source = next(iter(trial_score_sources)) if len(trial_score_sources) == 1 else None
            best_score_warnings = list(trial_score_warnings)
            best_flash_kb = max(fold_flash_sizes_kb)
            if len(trial_score_sources) > 1:
                best_score_warnings.append(EvaluationWarning(
                    code="MIXED_CLASSIFICATION_SCORE_SOURCES",
                    message="Validation folds produced mixed score sources; ROC/PR output is unavailable.",
                ))

    if best_score is None or best_trial_id is None or best_oof is None:
        raise ValueError(f"No successful trials for model: {model_id}")

    return _ModelSearchExecution(
        model_result={
            "best_score": best_score,
            "best_params": best_params,
            "best_fold_scores": best_fold_scores,
            "metric": config.metric.primary,
            "trials": trials,
            "allocated_trials": allocated_trials,
            "available_parameter_combinations": available_combinations,
            "actual_trials": len(trials),
            "trial_quota_limited_by_grid": allocated_trials is not None and available_combinations < allocated_trials,
            "training_time_sec": training_time_sec,
        },
        best_trial_id=best_trial_id,
        best_oof=best_oof,
        score_source=best_score_source,
        score_warnings=best_score_warnings,
        best_flash_kb=best_flash_kb,
    )


def _extract_classification_score(fitted_pipeline: Pipeline, validation_data: pd.DataFrame) -> _ScoreExtraction:
    warnings: list[EvaluationWarning] = []
    class_order = _pipeline_classes(fitted_pipeline)
    predict_proba = getattr(fitted_pipeline, "predict_proba", None)
    if callable(predict_proba):
        try:
            return _ScoreExtraction(
                values=predict_proba(validation_data),
                source="predict_proba",
                class_order=class_order,
            )
        except Exception as exc:
            warnings.append(EvaluationWarning(
                code="PREDICT_PROBA_FAILED",
                message=f"predict_proba failed; decision_function fallback was attempted: {exc}",
            ))
    decision_function = getattr(fitted_pipeline, "decision_function", None)
    if callable(decision_function):
        try:
            return _ScoreExtraction(
                values=decision_function(validation_data),
                source="decision_function",
                class_order=class_order,
                warnings=warnings,
            )
        except Exception as exc:
            warnings.append(EvaluationWarning(
                code="DECISION_FUNCTION_FAILED",
                message=f"decision_function score extraction failed: {exc}",
            ))
    return _ScoreExtraction(warnings=warnings)


def _pipeline_classes(fitted_pipeline: Pipeline) -> Optional[list[Any]]:
    classes = getattr(fitted_pipeline, "classes_", None)
    if classes is None and hasattr(fitted_pipeline, "named_steps"):
        classes = getattr(fitted_pipeline.named_steps.get("model"), "classes_", None)
    return _stable_python_values(classes) if classes is not None else None


def _apply_decision_threshold(score, threshold, target_label, label_encoder=None):
    if score.values is None or not score.class_order or len(score.class_order) != 2 or target_label is None:
        return None
    target_class = None
    if label_encoder is not None:
        target_class = next((index for index, value in enumerate(label_encoder.classes_) if str(value) == str(target_label)), None)
    else:
        target_class = next((value for value in score.class_order if str(value) == str(target_label)), None)
    if target_class not in score.class_order:
        return None
    other_class = next(value for value in score.class_order if value != target_class)
    values = np.asarray(score.values)
    if values.ndim == 2:
        target_scores = values[:, score.class_order.index(target_class)]
    elif values.ndim == 1:
        target_scores = values if target_class == score.class_order[1] else -values
    else:
        return None
    return np.where(target_scores >= threshold, target_class, other_class)


def _benchmark_model_inference(config, model_id, best_params, X, y, preprocessor) -> dict[str, Any]:
    """Benchmark one-row end-to-end Pipeline prediction after a full-data refit."""
    if X.empty:
        return {
            "inference_status": "not_generated",
            "inference_unavailable_reason": "benchmark_sample_unavailable",
        }
    try:
        model_config = next((item for item in config.models if item.id == model_id), None)
        effective_params = dict(best_params)
        if model_config and model_config.class_weight_policy:
            effective_params["class_weight"] = model_config.class_weight_policy
        pipeline = Pipeline(steps=[
            ("preprocess", clone(preprocessor)),
            ("model", build_model(model_id, config.task.type, effective_params, config.experiment.random_seed)),
        ])
        pipeline.fit(X, y)
        sample = X.iloc[:1]
        for _ in range(INFERENCE_WARMUP_RUNS):
            pipeline.predict(sample)
        timings = []
        for _ in range(INFERENCE_BENCHMARK_REPEATS):
            started = time.perf_counter()
            pipeline.predict(sample)
            timings.append((time.perf_counter() - started) * 1000 / len(sample))
        return {
            "inference_status": "available",
            "inference_latency_median_ms": float(np.median(timings)),
            "inference_latency_p95_ms": float(np.percentile(timings, 95)),
            "inference_benchmark_samples": len(sample),
            "inference_benchmark_repeats": INFERENCE_BENCHMARK_REPEATS,
        }
    except Exception as exc:
        return {
            "inference_status": "generation_failed",
            "inference_unavailable_reason": f"{type(exc).__name__}: {exc}",
            "inference_benchmark_samples": 1,
            "inference_benchmark_repeats": INFERENCE_BENCHMARK_REPEATS,
        }


def _configured_positive_label(config: ExperimentConfig, model_id: str):
    model_config = next((item for item in config.models if item.id == model_id), None)
    return model_config.threshold_target_label if model_config and model_config.threshold_target_label is not None else config.task.positive_label


def _build_artifact_safely(
    config: ExperimentConfig,
    model_id: str,
    execution: _ModelSearchExecution,
    detail_level: str,
    failures: list[ArtifactGenerationFailure],
    fit_time_sec: Optional[float] = None,
    search_evaluation_time_sec: Optional[float] = None,
    inference_benchmark: Optional[dict[str, Any]] = None,
    learning_curve: Optional[LearningCurveArtifact] = None,
    permutation_importance: Optional[PermutationImportanceArtifact] = None,
) -> Optional[EvaluationArtifact]:
    try:
        artifact = build_evaluation_artifact(
            model_id=model_id,
            trial_id=execution.best_trial_id,
            task_type=_evaluation_task_type(config, execution.best_oof),
            validation_strategy=config.validation.strategy,
            primary_metric=config.metric.primary,
            predictions=execution.best_oof,
            score_source=execution.score_source,
            random_seed=config.experiment.random_seed,
            detail_level=detail_level,
            regression_point_limit=1500,
            fold_scores=execution.model_result.get("best_fold_scores"),
            fit_time_sec=fit_time_sec,
            search_evaluation_time_sec=search_evaluation_time_sec,
            model_size_kb=execution.best_flash_kb,
            inference_benchmark=inference_benchmark,
            best_params=execution.model_result.get("best_params"),
            learning_curve=learning_curve,
            permutation_importance=permutation_importance,
            positive_label=_configured_positive_label(config, model_id),
        )
        diagnostic_warnings = _diagnostic_warnings(artifact)
        combined_warnings = _dedupe_warnings([
            *artifact.warnings, *execution.score_warnings, *diagnostic_warnings,
        ])
        if combined_warnings != artifact.warnings:
            artifact = artifact.model_copy(update={"warnings": combined_warnings})
        return artifact
    except Exception as exc:
        failures.append(ArtifactGenerationFailure(
            model_id=model_id,
            trial_id=execution.best_trial_id,
            message=f"{detail_level} artifact generation failed: {exc}",
        ))
        return None


def _diagnostic_warnings(artifact: EvaluationArtifact) -> list[EvaluationWarning]:
    warnings: list[EvaluationWarning] = []
    curve = artifact.learning_curve
    if curve and curve.status == "available" and curve.points:
        final = curve.points[-1]
        gap = final.train_score - final.validation_score if curve.metric_direction == "maximize" else final.validation_score - final.train_score
        if gap > 0.05:
            warnings.append(EvaluationWarning(
                code="LEARNING_CURVE_GENERALIZATION_GAP",
                message=f"学习曲线末端训练与验证分数差为 {gap:.4f}，可能存在泛化差距。",
            ))
        if len(curve.points) >= 3:
            earlier = curve.points[-3].validation_score
            improvement = final.validation_score - earlier if curve.metric_direction == "maximize" else earlier - final.validation_score
            if improvement > 0.03:
                warnings.append(EvaluationWarning(
                    code="LEARNING_CURVE_DATA_SIGNAL",
                    message=f"验证分数在后段随训练数据增加改善 {improvement:.4f}，更多数据可能仍有收益。",
                    severity="info",
                ))
    if curve and curve.status in {"generation_failed", "unavailable", "not_generated"}:
        warnings.append(EvaluationWarning(code="LEARNING_CURVE_UNAVAILABLE", message="学习曲线未能完整生成。", severity="info"))
    importance = artifact.permutation_importance
    if importance and importance.status in {"generation_failed", "unavailable", "not_generated"}:
        warnings.append(EvaluationWarning(code="PERMUTATION_IMPORTANCE_UNAVAILABLE", message="排列特征重要性未能完整生成。", severity="info"))
    return warnings


def _dedupe_warnings(warnings: list[EvaluationWarning]) -> list[EvaluationWarning]:
    result_by_code: dict[str, EvaluationWarning] = {}
    severity_rank = {"info": 0, "warning": 1, "critical": 2}
    for warning in warnings:
        previous = result_by_code.get(warning.code)
        if previous is None or severity_rank[warning.severity] > severity_rank[previous.severity]:
            result_by_code[warning.code] = warning
    return list(result_by_code.values())


def _build_diagnostics_safely(**kwargs):
    config = kwargs["config"]
    try:
        return build_best_model_diagnostics(**kwargs)
    except Exception as exc:
        reason = f"{type(exc).__name__}: {exc}"
        return (
            LearningCurveArtifact(
                status="generation_failed", metric=config.metric.primary,
                metric_direction=config.metric.direction,
                validation_strategy=config.validation.strategy,
                random_seed=config.experiment.random_seed,
                unavailable_reason=reason,
            ),
            PermutationImportanceArtifact(
                status="generation_failed", metric=config.metric.primary,
                metric_direction=config.metric.direction,
                random_seed=config.experiment.random_seed,
                unavailable_reason=reason,
            ),
        )


def _evaluation_task_type(config: ExperimentConfig, predictions: OOFPredictionData) -> str:
    if config.task.type == "regression":
        return "regression"
    labels = _stable_python_values([*predictions.y_true, *predictions.y_pred])
    return "binary_classification" if len(labels) <= 2 else "multiclass_classification"


def _stable_python_values(values) -> list[Any]:
    result: list[Any] = []
    for value in values:
        python_value = value.item() if isinstance(value, np.generic) else value
        if not any(python_value == existing and type(python_value) is type(existing) for existing in result):
            result.append(python_value)
    return result


def _python_value(value: Any) -> Any:
    return value.item() if isinstance(value, np.generic) else value


def _is_better_score(candidate: float, current: float, reverse: bool) -> bool:
    return candidate > current if reverse else candidate < current


def _resolve_dataset_path(config: ExperimentConfig, config_path: Path) -> Path:
    if config.dataset.source_path:
        path = Path(config.dataset.source_path)
    else:
        path = Path(config.dataset.filename)

    if not path.is_absolute():
        path = config_path.parent / path

    if not path.exists():
        raise FileNotFoundError(f"Dataset file does not exist: {path}")

    return path


def _build_preprocessor(X: pd.DataFrame) -> ColumnTransformer:
    numeric_features = X.select_dtypes(include=["number", "bool"]).columns.tolist()
    categorical_features = [column for column in X.columns if column not in numeric_features]

    transformers = []
    if numeric_features:
        transformers.append(
            (
                "numeric",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="median")),
                        ("scaler", StandardScaler()),
                    ]
                ),
                numeric_features,
            )
        )
    if categorical_features:
        transformers.append(
            (
                "categorical",
                Pipeline(
                    steps=[
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("encoder", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                categorical_features,
            )
        )

    return ColumnTransformer(transformers=transformers)


def _evaluate(config: ExperimentConfig, y_true, y_pred, label_encoder=None) -> float:
    if config.task.type == "classification":
        positive = None
        if config.task.positive_label is not None and label_encoder is not None:
            positive = next((index for index, value in enumerate(label_encoder.classes_) if str(value) == str(config.task.positive_label)), None)
        return evaluate_classification(y_true, y_pred, config.metric.primary, positive)
    return evaluate_regression(y_true, y_pred, config.metric.primary)


def _validate_leave_one_group_out(
    config: ExperimentConfig,
    target: pd.Series,
    groups: Optional[pd.Series],
    warnings: list[str],
) -> None:
    if groups is None:
        raise ValueError("Leave-One-Group-Out 需要选择 Group / Subject 字段。")
    unique_groups = list(pd.unique(groups))
    if len(unique_groups) < 2:
        raise ValueError("Leave-One-Group-Out 至少需要 2 个不同 Group。")
    if len(unique_groups) > 30:
        warnings.append(f"Leave-One-Group-Out 将产生 {len(unique_groups)} 个 Fold，训练成本较高。")
    if config.task.type != "classification":
        return
    invalid_training_folds = []
    single_class_validation_folds = []
    for group in unique_groups:
        held_out = groups.eq(group) if not pd.isna(group) else groups.isna()
        if target.loc[~held_out].nunique(dropna=False) < 2:
            invalid_training_folds.append(group)
        if target.loc[held_out].nunique(dropna=False) < 2:
            single_class_validation_folds.append(group)
    if invalid_training_folds:
        raise ValueError("部分 Leave-One-Group-Out 训练折类别不足，无法训练分类模型。")
    if single_class_validation_folds:
        warnings.append("部分验证折只包含单一类别，AUC / PR 等指标可能不可用。")


def _build_deployment_report(config: ExperimentConfig) -> dict:
    return {
        "flash_limit_enabled": bool(config.resource_constraints.flash_limit_enabled),
        "flash_limit_kb": config.resource_constraints.flash_limit_kb,
        "flash_evaluations": {},
        "ram_limit_enabled": bool(config.resource_constraints.ram_limit_enabled),
        "ram_limit_kb": config.resource_constraints.ram_limit_kb,
        "ram_measurement_status": "unsupported",
    }
