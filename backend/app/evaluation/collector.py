from typing import Any, Optional, Sequence

import numpy as np

from app.evaluation.schemas import OOFPredictionData, PredictionCoverage


_MISSING = object()


class OOFPredictionCollector:
    def __init__(self, sample_count: int, global_class_order: Optional[Sequence[Any]] = None) -> None:
        if sample_count < 0:
            raise ValueError("sample_count must be non-negative")
        self.sample_count = sample_count
        self.global_class_order = list(global_class_order) if global_class_order is not None else None
        self._y_true = [_MISSING] * sample_count
        self._y_pred = [_MISSING] * sample_count
        self._y_score = [_MISSING] * sample_count
        self._fold_indices = [-1] * sample_count
        self._write_counts = [0] * sample_count
        self._score_seen = False

    def add_fold(
        self,
        validation_indices: Sequence[int],
        y_true: Sequence[Any],
        y_pred: Sequence[Any],
        fold_index: int,
        y_score: Optional[Sequence[Any]] = None,
        class_order: Optional[Sequence[Any]] = None,
    ) -> None:
        indices = [int(value) for value in validation_indices]
        true_values = list(y_true)
        pred_values = list(y_pred)
        if len(indices) != len(true_values) or len(indices) != len(pred_values):
            raise ValueError("validation_indices, y_true, and y_pred must have equal lengths")
        if y_score is not None and len(y_score) != len(indices):
            raise ValueError("y_score length must match validation_indices")
        if any(index < 0 or index >= self.sample_count for index in indices):
            raise IndexError("validation index is outside the OOF sample range")
        aligned_scores = self._align_scores(y_score, class_order) if y_score is not None else None
        for offset, index in enumerate(indices):
            self._write_counts[index] += 1
            if self._write_counts[index] > 1:
                continue
            self._y_true[index] = _python_value(true_values[offset])
            self._y_pred[index] = _python_value(pred_values[offset])
            self._fold_indices[index] = int(fold_index)
            if aligned_scores is not None:
                self._y_score[index] = aligned_scores[offset]
                self._score_seen = True

    def finalize(self) -> OOFPredictionData:
        positions = [index for index, value in enumerate(self._y_pred) if value is not _MISSING]
        predicted = len(positions)
        duplicates = sum(max(0, count - 1) for count in self._write_counts)
        coverage = PredictionCoverage(
            original_count=self.sample_count,
            predicted_count=predicted,
            missing_count=self.sample_count - predicted,
            duplicate_count=duplicates,
            complete_oof=predicted == self.sample_count and duplicates == 0,
        )
        scores = None
        if self._score_seen:
            scores = [None if self._y_score[index] is _MISSING else self._y_score[index] for index in positions]
        return OOFPredictionData(
            sample_positions=positions,
            y_true=[self._y_true[index] for index in positions],
            y_pred=[self._y_pred[index] for index in positions],
            y_score=scores,
            score_class_order=self.global_class_order,
            fold_indices=[self._fold_indices[index] for index in positions],
            coverage=coverage,
        )

    def _align_scores(self, y_score: Sequence[Any], class_order: Optional[Sequence[Any]]) -> list[Any]:
        array = np.asarray(y_score)
        if array.ndim == 1:
            return [_finite_or_none(value) for value in array]
        if array.ndim != 2:
            raise ValueError("y_score must be one- or two-dimensional")
        if class_order is None or len(class_order) != array.shape[1]:
            raise ValueError("two-dimensional y_score requires matching class_order")
        if self.global_class_order is None:
            self.global_class_order = list(class_order)
        unknown = [label for label in class_order if label not in self.global_class_order]
        if unknown:
            raise ValueError(f"score class_order contains unknown labels: {unknown}")
        source = {label: index for index, label in enumerate(class_order)}
        return [[_finite_or_none(row[source[label]]) if label in source else None for label in self.global_class_order] for row in array]


def _python_value(value: Any) -> Any:
    result = value.item() if isinstance(value, np.generic) else value
    if isinstance(result, (float, np.floating)) and not np.isfinite(result):
        raise ValueError("OOF labels and predictions must be finite")
    return result


def _finite_or_none(value: Any) -> Optional[float]:
    numeric = float(value)
    return numeric if np.isfinite(numeric) else None
