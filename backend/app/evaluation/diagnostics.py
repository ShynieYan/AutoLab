import time
from collections import defaultdict
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.pipeline import Pipeline

from app.automl.config_schema import ExperimentConfig
from app.automl.evaluator import evaluate_classification, evaluate_regression
from app.automl.model_registry import build_model
from app.automl.validation import build_splitter
from app.evaluation.schemas import (
    LearningCurveArtifact,
    LearningCurvePoint,
    PermutationImportanceArtifact,
    PermutationImportanceItem,
)


TRAIN_FRACTIONS = (0.2, 0.4, 0.6, 0.8, 1.0)
PERMUTATION_REPEATS = 3
PERMUTATION_FEATURE_LIMIT = 100
PERMUTATION_SAMPLE_LIMIT = 2000
DIAGNOSTIC_FOLD_LIMIT = 10


def build_best_model_diagnostics(
    config: ExperimentConfig,
    model_id: str,
    best_params: dict,
    X: pd.DataFrame,
    y: pd.Series,
    groups: Optional[pd.Series],
    preprocessor,
    label_encoder=None,
) -> tuple[LearningCurveArtifact, PermutationImportanceArtifact]:
    learning_started = time.perf_counter()
    learning = _empty_learning(config, "generation_failed")
    importance = _empty_importance(config, "not_generated")
    point_scores: dict[float, dict[str, list[float]]] = {
        fraction: {"train": [], "validation": [], "sizes": []} for fraction in TRAIN_FRACTIONS
    }
    missing_reasons: list[str] = []
    full_fold_models: list[tuple[Pipeline, pd.DataFrame, pd.Series]] = []
    selected_model_config = next((item for item in config.models if item.id == model_id), None)
    try:
        splitter = build_splitter(config)
        split_values = list(splitter.split(X, y, groups))
        if len(split_values) > DIAGNOSTIC_FOLD_LIMIT:
            missing_reasons.append(f"验证策略产生 {len(split_values)} 个 Fold；高级诊断固定使用前 {DIAGNOSTIC_FOLD_LIMIT} 个 Fold 控制计算成本。")
            split_values = split_values[:DIAGNOSTIC_FOLD_LIMIT]
        for fold_index, (train_index, validation_index) in enumerate(split_values, start=1):
            for fraction in TRAIN_FRACTIONS:
                subset = _training_subset(
                    train_index, fraction, y, groups,
                    group_validation=config.validation.strategy in {"group_k_fold", "leave_one_group_out"},
                    task_type=config.task.type,
                    random_seed=config.experiment.random_seed + fold_index,
                )
                if subset is None:
                    missing_reasons.append(f"Fold {fold_index} / {int(fraction * 100)}%：无法构造有效训练子集。")
                    continue
                try:
                    pipeline = Pipeline(steps=[
                        ("preprocess", clone(preprocessor)),
                        ("model", build_model(model_id, config.task.type, best_params, config.experiment.random_seed)),
                    ])
                    pipeline.fit(X.iloc[subset], y.iloc[subset])
                    train_predictions = _predict(config, pipeline, X.iloc[subset], label_encoder, selected_model_config)
                    validation_predictions = _predict(config, pipeline, X.iloc[validation_index], label_encoder, selected_model_config)
                    point_scores[fraction]["train"].append(_score(config, y.iloc[subset], train_predictions, label_encoder))
                    point_scores[fraction]["validation"].append(_score(config, y.iloc[validation_index], validation_predictions, label_encoder))
                    point_scores[fraction]["sizes"].append(len(subset))
                    if fraction == 1.0:
                        full_fold_models.append((pipeline, X.iloc[validation_index].copy(), y.iloc[validation_index].copy()))
                except Exception as exc:
                    missing_reasons.append(f"Fold {fold_index} / {int(fraction * 100)}%：{type(exc).__name__}。")
        points = []
        for fraction in TRAIN_FRACTIONS:
            values = point_scores[fraction]
            if not values["validation"]:
                continue
            points.append(LearningCurvePoint(
                train_fraction=fraction,
                train_size=int(round(float(np.mean(values["sizes"])))),
                train_score=float(np.mean(values["train"])),
                validation_score=float(np.mean(values["validation"])),
                train_score_std=float(np.std(values["train"])),
                validation_score_std=float(np.std(values["validation"])),
                successful_folds=len(values["validation"]),
            ))
        learning = LearningCurveArtifact(
            status="available" if len(points) >= 2 else "not_generated",
            metric=config.metric.primary,
            metric_direction=config.metric.direction,
            points=points,
            validation_strategy=config.validation.strategy,
            random_seed=config.experiment.random_seed,
            diagnostic_time_sec=time.perf_counter() - learning_started,
            missing_reasons=missing_reasons,
            unavailable_reason=None if len(points) >= 2 else "insufficient_learning_curve_points",
        )
    except Exception as exc:
        learning = _empty_learning(config, "generation_failed", f"{type(exc).__name__}: {exc}")
        learning = learning.model_copy(update={"diagnostic_time_sec": time.perf_counter() - learning_started})

    importance_started = time.perf_counter()
    try:
        importance = _permutation_importance(config, full_fold_models, label_encoder, selected_model_config)
    except Exception as exc:
        importance = _empty_importance(config, "generation_failed", f"{type(exc).__name__}: {exc}")
    importance = importance.model_copy(update={"diagnostic_time_sec": time.perf_counter() - importance_started})
    return learning, importance


def _permutation_importance(config, fold_models, label_encoder, model_config):
    if not fold_models:
        return _empty_importance(config, "not_generated", "full_fraction_fold_models_unavailable")
    feature_names = list(fold_models[0][1].columns)
    selected_features = feature_names[:PERMUTATION_FEATURE_LIMIT]
    values: dict[str, list[float]] = defaultdict(list)
    evaluated_samples = 0
    for fold_number, (pipeline, validation_X, validation_y) in enumerate(fold_models, start=1):
        sample_positions = _diagnostic_sample_positions(validation_y, config.task.type, config.experiment.random_seed + fold_number)
        sample_X = validation_X.iloc[sample_positions].copy()
        sample_y = validation_y.iloc[sample_positions]
        baseline = _score(config, sample_y, _predict(config, pipeline, sample_X, label_encoder, model_config), label_encoder)
        evaluated_samples += len(sample_X)
        for feature_index, feature in enumerate(selected_features):
            for repeat in range(PERMUTATION_REPEATS):
                rng = np.random.default_rng(config.experiment.random_seed + fold_number * 1009 + feature_index * 31 + repeat)
                permuted = sample_X.copy()
                permuted[feature] = rng.permutation(permuted[feature].to_numpy())
                permuted_score = _score(config, sample_y, _predict(config, pipeline, permuted, label_encoder, model_config), label_encoder)
                change = baseline - permuted_score if config.metric.direction == "maximize" else permuted_score - baseline
                values[feature].append(float(change))
    ranked = sorted(
        ((feature, float(np.mean(scores)), float(np.std(scores))) for feature, scores in values.items()),
        key=lambda item: item[1], reverse=True,
    )
    items = [PermutationImportanceItem(
        rank=index, feature_name=feature, importance_mean=importance_mean, importance_std=importance_std,
    ) for index, (feature, importance_mean, importance_std) in enumerate(ranked, start=1)]
    return PermutationImportanceArtifact(
        status="available" if items else "not_generated",
        metric=config.metric.primary,
        metric_direction=config.metric.direction,
        items=items,
        n_repeats=PERMUTATION_REPEATS,
        random_seed=config.experiment.random_seed,
        evaluated_folds=len(fold_models),
        evaluated_sample_count=evaluated_samples,
        feature_limit=PERMUTATION_FEATURE_LIMIT,
        truncated=len(feature_names) > len(selected_features),
        unavailable_reason=None if items else "no_feature_importance_values",
        limitations=[
            "排列特征重要性表示打乱该字段后模型性能的变化，不代表因果关系；高度相关字段可能分摊重要性。",
            *([f"特征数超过 {PERMUTATION_FEATURE_LIMIT}，本次按稳定输入顺序计算前 {PERMUTATION_FEATURE_LIMIT} 个字段。"] if len(feature_names) > len(selected_features) else []),
        ],
    )


def _training_subset(train_index, fraction, y, groups, group_validation, task_type, random_seed):
    indices = np.asarray(train_index, dtype=int)
    if fraction >= 1:
        return indices
    if group_validation and groups is not None:
        train_groups = groups.iloc[indices]
        unique_groups = list(dict.fromkeys(train_groups.tolist()))
        required = max(1, int(np.ceil(len(unique_groups) * fraction)))
        selected = set(unique_groups[:required])
        subset = indices[train_groups.isin(selected).to_numpy()]
    elif task_type == "classification":
        rng = np.random.default_rng(random_seed + int(fraction * 100))
        pieces = []
        train_y = y.iloc[indices].to_numpy()
        for label in np.unique(train_y):
            class_indices = indices[train_y == label].copy()
            rng.shuffle(class_indices)
            pieces.append(class_indices[:max(1, int(np.floor(len(class_indices) * fraction)))])
        subset = np.sort(np.concatenate(pieces)) if pieces else np.asarray([], dtype=int)
    else:
        rng = np.random.default_rng(random_seed + int(fraction * 100))
        subset = indices.copy()
        rng.shuffle(subset)
        subset = np.sort(subset[:max(2, int(np.floor(len(subset) * fraction)))])
    if len(subset) < 2:
        return None
    if task_type == "classification" and len(np.unique(y.iloc[subset])) < 2:
        return None
    return subset


def _diagnostic_sample_positions(y, task_type, random_seed):
    if len(y) <= PERMUTATION_SAMPLE_LIMIT:
        return np.arange(len(y), dtype=int)
    rng = np.random.default_rng(random_seed)
    if task_type == "classification":
        values = y.to_numpy()
        pieces = []
        for label in np.unique(values):
            positions = np.flatnonzero(values == label)
            count = max(1, int(round(PERMUTATION_SAMPLE_LIMIT * len(positions) / len(values))))
            pieces.append(rng.choice(positions, size=min(count, len(positions)), replace=False))
        return np.sort(np.concatenate(pieces))[:PERMUTATION_SAMPLE_LIMIT]
    return np.sort(rng.choice(len(y), size=PERMUTATION_SAMPLE_LIMIT, replace=False))


def _predict(config, pipeline, X, label_encoder, model_config):
    if config.task.type != "classification" or model_config is None or model_config.decision_threshold is None:
        return pipeline.predict(X)
    classes = list(getattr(pipeline, "classes_", getattr(pipeline.named_steps["model"], "classes_", [])))
    if len(classes) != 2:
        return pipeline.predict(X)
    target = None
    if label_encoder is not None:
        target = next((index for index, value in enumerate(label_encoder.classes_) if str(value) == str(model_config.threshold_target_label)), None)
    if target not in classes:
        return pipeline.predict(X)
    if callable(getattr(pipeline, "predict_proba", None)):
        scores = pipeline.predict_proba(X)[:, classes.index(target)]
    elif callable(getattr(pipeline, "decision_function", None)):
        raw = np.asarray(pipeline.decision_function(X))
        scores = raw if target == classes[1] else -raw
    else:
        return pipeline.predict(X)
    other = next(value for value in classes if value != target)
    return np.where(scores >= model_config.decision_threshold, target, other)


def _score(config, y_true, predictions, label_encoder=None):
    positive = None
    if config.task.type == "classification" and config.task.positive_label is not None and label_encoder is not None:
        positive = next((index for index, value in enumerate(label_encoder.classes_) if str(value) == str(config.task.positive_label)), None)
    return evaluate_classification(y_true, predictions, config.metric.primary, positive) if config.task.type == "classification" else evaluate_regression(y_true, predictions, config.metric.primary)


def _empty_learning(config, status, reason=None):
    return LearningCurveArtifact(
        status=status,
        metric=config.metric.primary,
        metric_direction=config.metric.direction,
        validation_strategy=config.validation.strategy,
        random_seed=config.experiment.random_seed,
        unavailable_reason=reason,
    )


def _empty_importance(config, status, reason=None):
    return PermutationImportanceArtifact(
        status=status,
        metric=config.metric.primary,
        metric_direction=config.metric.direction,
        random_seed=config.experiment.random_seed,
        feature_limit=PERMUTATION_FEATURE_LIMIT,
        unavailable_reason=reason,
        limitations=["排列特征重要性表示打乱该字段后模型性能的变化，不代表因果关系；高度相关字段可能分摊重要性。"],
    )
