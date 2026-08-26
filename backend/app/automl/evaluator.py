import math

from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, mean_squared_error, r2_score


def evaluate_classification(y_true, y_pred, metric: str, positive_label=None) -> float:
    if metric == "f1":
        labels = sorted(set(y_true))
        pos_label = positive_label if positive_label in labels else (labels[-1] if labels else 1)
        return float(f1_score(y_true, y_pred, average="binary", pos_label=pos_label))
    if metric == "macro_f1":
        return float(f1_score(y_true, y_pred, average="macro"))
    if metric == "accuracy":
        return float(accuracy_score(y_true, y_pred))
    raise ValueError(f"Unsupported classification metric: {metric}")


def evaluate_regression(y_true, y_pred, metric: str) -> float:
    if metric == "rmse":
        return float(math.sqrt(mean_squared_error(y_true, y_pred)))
    if metric == "mae":
        return float(mean_absolute_error(y_true, y_pred))
    if metric == "r2":
        return float(r2_score(y_true, y_pred))
    raise ValueError(f"Unsupported regression metric: {metric}")
