import numpy as np
import pytest

from app.evaluation.collector import OOFPredictionCollector


def test_complete_oof_and_numpy_values_are_json_safe() -> None:
    collector = OOFPredictionCollector(3)
    collector.add_fold(np.array([0, 2]), np.array([0, 1]), np.array([0, 1]), 1)
    collector.add_fold([1], [0], [0], 2)
    data = collector.finalize()
    assert data.coverage.complete_oof
    assert data.model_dump(mode="json")["y_true"] == [0, 0, 1]


def test_partial_and_duplicate_coverage_are_reported() -> None:
    collector = OOFPredictionCollector(3)
    collector.add_fold([0, 1], [0, 1], [0, 1], 1)
    collector.add_fold([1], [1], [1], 2)
    coverage = collector.finalize().coverage
    assert coverage.missing_count == 1
    assert coverage.duplicate_count == 1
    assert not coverage.complete_oof


@pytest.mark.parametrize("indices,true,pred,error", [([3], [1], [1], IndexError), ([0], [1, 2], [1], ValueError)])
def test_invalid_fold_writes_are_rejected(indices, true, pred, error) -> None:
    with pytest.raises(error):
        OOFPredictionCollector(2).add_fold(indices, true, pred, 1)


def test_score_columns_align_to_global_labels_with_missing_class() -> None:
    collector = OOFPredictionCollector(2, global_class_order=["a", "b", "c"])
    collector.add_fold([0, 1], ["a", "b"], ["a", "b"], 1, [[0.8, 0.2], [0.1, 0.9]], ["a", "b"])
    assert collector.finalize().y_score == [[0.8, 0.2, None], [0.1, 0.9, None]]
