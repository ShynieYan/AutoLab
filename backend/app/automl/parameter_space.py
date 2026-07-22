from dataclasses import dataclass
from itertools import product
from typing import Any, Literal, Optional

from app.automl.model_registry import get_model_spec


ParameterType = Literal["integer", "float", "categorical", "nullable_integer"]


@dataclass(frozen=True)
class ParameterRule:
    name: str
    parameter_type: ParameterType
    safe_values: tuple[Any, ...]
    expanded_values: tuple[Any, ...]
    complexity_direction: Literal["higher", "lower", "neutral"] = "neutral"


@dataclass(frozen=True)
class ModelParameterProtocol:
    model_id: str
    parameters: tuple[ParameterRule, ...]

    @property
    def supported(self) -> bool:
        return bool(self.parameters)


def _p(name, kind, safe, expanded, direction="neutral"):
    return ParameterRule(name, kind, tuple(safe), tuple(expanded), direction)


_TREE = (
    _p("max_depth", "nullable_integer", [3, 5, 6, 8, 12, None], [2, 3, 5, 6, 8, 12, 16, None], "higher"),
    _p("min_samples_leaf", "integer", [1, 2, 3, 5, 8], [1, 2, 3, 5, 8, 12], "lower"),
)
_FOREST = (
    _p("n_estimators", "integer", [25, 50, 100, 150, 200], [25, 50, 100, 150, 200, 300], "higher"),
    *_TREE,
)
_BOOSTING = (
    _p("n_estimators", "integer", [25, 50, 100, 150, 200], [25, 50, 100, 150, 200, 300], "higher"),
    _p("max_depth", "integer", [1, 2, 3, 4, 6, 8], [1, 2, 3, 4, 6, 8, 10], "higher"),
    _p("learning_rate", "float", [0.01, 0.03, 0.05, 0.1, 0.2], [0.005, 0.01, 0.03, 0.05, 0.1, 0.2, 0.3], "higher"),
)


PROTOCOLS: dict[str, ModelParameterProtocol] = {
    "linear_regression": ModelParameterProtocol("linear_regression", ()),
    "logistic_regression": ModelParameterProtocol("logistic_regression", (_p("C", "float", [0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0], [0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0], "higher"),)),
    "ridge": ModelParameterProtocol("ridge", (_p("alpha", "float", [0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0], [0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0], "lower"),)),
    "decision_tree_classifier": ModelParameterProtocol("decision_tree_classifier", _TREE),
    "decision_tree_regressor": ModelParameterProtocol("decision_tree_regressor", _TREE),
    "random_forest": ModelParameterProtocol("random_forest", _FOREST),
    "random_forest_regressor": ModelParameterProtocol("random_forest_regressor", _FOREST),
    "gradient_boosting_classifier": ModelParameterProtocol("gradient_boosting_classifier", _BOOSTING),
    "gradient_boosting_regressor": ModelParameterProtocol("gradient_boosting_regressor", _BOOSTING),
    "xgboost_classifier": ModelParameterProtocol("xgboost_classifier", _BOOSTING),
    "xgboost_regressor": ModelParameterProtocol("xgboost_regressor", _BOOSTING),
    "svm": ModelParameterProtocol("svm", (
        _p("C", "float", [0.1, 0.5, 1.0, 2.0, 5.0, 10.0], [0.03, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0], "higher"),
        _p("gamma", "categorical", ["scale", "auto"], ["scale", "auto"], "neutral"),
        _p("kernel", "categorical", ["linear", "rbf"], ["linear", "rbf"], "neutral"),
    )),
    "svr": ModelParameterProtocol("svr", (
        _p("C", "float", [0.1, 0.5, 1.0, 2.0, 5.0, 10.0], [0.03, 0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0], "higher"),
        _p("gamma", "categorical", ["scale", "auto"], ["scale", "auto"], "neutral"),
        _p("epsilon", "float", [0.01, 0.05, 0.1, 0.2, 0.5], [0.005, 0.01, 0.05, 0.1, 0.2, 0.5, 1.0], "lower"),
    )),
    "knn_classifier": ModelParameterProtocol("knn_classifier", (_p("n_neighbors", "integer", [1, 3, 5, 7, 9, 15, 21], [1, 3, 5, 7, 9, 15, 21, 31], "lower"), _p("weights", "categorical", ["uniform", "distance"], ["uniform", "distance"]))),
    "knn_regressor": ModelParameterProtocol("knn_regressor", (_p("n_neighbors", "integer", [1, 3, 5, 7, 9, 15, 21], [1, 3, 5, 7, 9, 15, 21, 31], "lower"), _p("weights", "categorical", ["uniform", "distance"], ["uniform", "distance"]))),
    "gaussian_nb": ModelParameterProtocol("gaussian_nb", (_p("var_smoothing", "float", [1e-11, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6], [1e-12, 1e-11, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6, 1e-5], "neutral"),)),
}


def get_parameter_protocol(model_id: str) -> ModelParameterProtocol:
    return PROTOCOLS.get(model_id, ModelParameterProtocol(model_id, ()))


def default_parameter_space(model_id: str, task_type: str, budget: str) -> dict[str, list[Any]]:
    spec = get_model_spec(model_id, task_type)
    return {key: list(values) for key, values in (spec.default_search_space.get(budget) or spec.default_search_space.get("quick") or {}).items()}


def validate_parameter_space(model_id: str, space: dict[str, list[Any]]) -> None:
    protocol = get_parameter_protocol(model_id)
    if not protocol.supported:
        raise ValueError("当前版本暂不支持该模型的参数空间自动调整。")
    rules = {item.name: item for item in protocol.parameters}
    if not space:
        raise ValueError("模型级参数空间不能为空。")
    for name, values in space.items():
        if name not in rules:
            raise ValueError(f"参数 {name} 不在模型 {model_id} 的受控协议中。")
        if not isinstance(values, list) or not values:
            raise ValueError(f"参数 {name} 必须包含至少一个候选值。")
        if any(value not in rules[name].expanded_values for value in values):
            raise ValueError(f"参数 {name} 包含超出安全边界的值。")


def grid_size(space: dict[str, list[Any]]) -> int:
    result = 1
    for values in space.values():
        result *= len(values)
    return result


def grid_from_space(space: dict[str, list[Any]]) -> list[dict[str, Any]]:
    if not space:
        return [{}]
    keys = list(space)
    return [dict(zip(keys, values)) for values in product(*(space[key] for key in keys))]


def boundary_expansion(model_id: str, current: dict[str, list[Any]], best_params: dict[str, Any]) -> Optional[tuple[str, list[Any], list[Any]]]:
    rules = {item.name: item for item in get_parameter_protocol(model_id).parameters}
    for name, before in current.items():
        if name not in best_params or name not in rules or not before:
            continue
        best = best_params[name]
        if best not in {before[0], before[-1]}:
            continue
        expanded = list(before)
        candidates = list(rules[name].expanded_values)
        index = candidates.index(best) if best in candidates else -1
        neighbor = index - 1 if best == before[0] else index + 1
        if 0 <= neighbor < len(candidates) and candidates[neighbor] not in expanded:
            expanded.append(candidates[neighbor])
            expanded.sort(key=lambda value: (value is None, str(value) if isinstance(value, str) else value if value is not None else 0))
            return name, list(before), expanded
    return None


def complexity_adjustment(model_id: str, current: dict[str, list[Any]], reduce: bool) -> Optional[tuple[str, list[Any], list[Any]]]:
    for rule in get_parameter_protocol(model_id).parameters:
        if rule.complexity_direction == "neutral" or rule.name not in current:
            continue
        before = list(current[rule.name])
        safe = [value for value in rule.expanded_values if isinstance(value, (int, float)) and not isinstance(value, bool)]
        current_numeric = [value for value in before if isinstance(value, (int, float)) and not isinstance(value, bool)]
        if not safe or not current_numeric:
            continue
        low, high = min(current_numeric), max(current_numeric)
        if reduce == (rule.complexity_direction == "higher"):
            candidates = [value for value in safe if value <= low]
            after = candidates[-3:]
        else:
            candidates = [value for value in safe if value >= high]
            after = candidates[:3]
        if after and after != before:
            return rule.name, before, after
    return None


def narrow_around_best(model_id: str, current: dict[str, list[Any]], best_params: dict[str, Any]) -> Optional[tuple[str, list[Any], list[Any]]]:
    rules = {item.name: item for item in get_parameter_protocol(model_id).parameters}
    for name, before in current.items():
        if name not in rules or name not in best_params or len(before) <= 1:
            continue
        best = best_params[name]
        if best in before:
            return name, list(before), [best]
    return None
