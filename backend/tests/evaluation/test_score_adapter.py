import pytest

from app.evaluation.score_adapter import adapt_binary_score, validate_multiclass_scores


def test_binary_2d_probability_selects_positive_column() -> None:
    adapted = adapt_binary_score([[0.8, 0.2], [0.1, 0.9]], "predict_proba", "yes", ["no", "yes"])
    assert adapted.values == [0.2, 0.9]


def test_binary_1d_decision_score_is_supported() -> None:
    adapted = adapt_binary_score([-1.0, 2.0], "decision_function", 1)
    assert adapted.values == [-1.0, 2.0]


def test_predict_labels_are_not_accepted_as_scores() -> None:
    assert adapt_binary_score([0, 1], "predict", 1).values is None


def test_invalid_dimension_degrades_safely() -> None:
    assert adapt_binary_score([[[0.1]]], "predict_proba", 1).values is None


def test_multiclass_score_alignment_fills_missing_class() -> None:
    aligned = validate_multiclass_scores([[0.8, 0.2]], ["a", "c"], ["a", "b", "c"])
    assert aligned == [[0.8, None, 0.2]]


def test_multiclass_invalid_shape_is_rejected() -> None:
    with pytest.raises(ValueError):
        validate_multiclass_scores([0.1, 0.9], ["a", "b"], ["a", "b"])
