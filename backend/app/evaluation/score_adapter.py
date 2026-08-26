from dataclasses import dataclass
from typing import Any, Literal, Optional, Sequence

import numpy as np


@dataclass(frozen=True)
class AdaptedBinaryScore:
    values: Optional[list[float]]
    source: Literal["predict_proba", "decision_function", "unavailable"]
    unavailable_reason: Optional[str] = None


@dataclass(frozen=True)
class AdaptedMulticlassScore:
    values: Optional[list[list[float]]]
    source: Literal["predict_proba", "decision_function", "unavailable"]
    unavailable_reason: Optional[str] = None


def adapt_binary_score(
    y_score: Optional[Sequence[Any]],
    source: Optional[str],
    positive_label: Any,
    class_order: Optional[Sequence[Any]] = None,
) -> AdaptedBinaryScore:
    if y_score is None:
        return AdaptedBinaryScore(None, "unavailable", "No probability or decision score was provided.")
    if source not in {"predict_proba", "decision_function"}:
        return AdaptedBinaryScore(None, "unavailable", "Score source is missing or unsupported.")
    array = np.asarray(y_score, dtype=object)
    if array.ndim == 1:
        values = _finite_values(array)
        if values is not None and class_order is not None and len(class_order) == 2:
            try:
                positive_index = list(class_order).index(positive_label)
            except ValueError:
                return AdaptedBinaryScore(None, "unavailable", "Positive label is absent from score class_order.")
            if positive_index == 0:
                values = [-value for value in values]
    elif array.ndim == 2:
        if class_order is None or len(class_order) != array.shape[1]:
            return AdaptedBinaryScore(None, "unavailable", "Two-dimensional scores require matching class_order.")
        try:
            column = list(class_order).index(positive_label)
        except ValueError:
            return AdaptedBinaryScore(None, "unavailable", "Positive label is absent from score class_order.")
        values = _finite_values(array[:, column])
    else:
        return AdaptedBinaryScore(None, "unavailable", "Score data must be one- or two-dimensional.")
    if values is None:
        return AdaptedBinaryScore(None, "unavailable", "Score data contains non-finite values.")
    return AdaptedBinaryScore(values, source)


def validate_multiclass_scores(
    y_score: Sequence[Any], class_order: Sequence[Any], global_labels: Sequence[Any]
) -> list[list[Optional[float]]]:
    array = np.asarray(y_score, dtype=object)
    if array.ndim != 2 or array.shape[1] != len(class_order):
        raise ValueError("multiclass scores require a two-dimensional array matching class_order")
    unknown = [label for label in class_order if label not in global_labels]
    if unknown:
        raise ValueError(f"score data contains unknown classes: {unknown}")
    columns = {label: index for index, label in enumerate(class_order)}
    return [[_finite_value(row[columns[label]]) if label in columns else None for label in global_labels] for row in array]


def adapt_multiclass_score(
    y_score: Optional[Sequence[Any]],
    source: Optional[str],
    class_order: Optional[Sequence[Any]],
    global_labels: Sequence[Any],
) -> AdaptedMulticlassScore:
    if y_score is None:
        return AdaptedMulticlassScore(None, "unavailable", "No probability or decision score was provided.")
    if source not in {"predict_proba", "decision_function"}:
        return AdaptedMulticlassScore(None, "unavailable", "Score source is missing or unsupported.")
    if class_order is None:
        return AdaptedMulticlassScore(None, "unavailable", "Multiclass scores require class_order.")
    try:
        aligned = validate_multiclass_scores(y_score, class_order, global_labels)
    except (TypeError, ValueError) as exc:
        return AdaptedMulticlassScore(None, "unavailable", str(exc))
    if any(value is None for row in aligned for value in row):
        return AdaptedMulticlassScore(None, "unavailable", "Multiclass score data is incomplete or contains non-finite values.")
    return AdaptedMulticlassScore([[float(value) for value in row] for row in aligned], source)


def _finite_values(values: Sequence[Any]) -> Optional[list[float]]:
    result = [_finite_value(value) for value in values]
    return None if any(value is None for value in result) else [float(value) for value in result]


def _finite_value(value: Any) -> Optional[float]:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    return numeric if np.isfinite(numeric) else None
