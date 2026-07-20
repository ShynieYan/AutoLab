from dataclasses import dataclass
from importlib.util import find_spec
from typing import Any, Callable, Optional

from sklearn.ensemble import (
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.linear_model import LinearRegression, LogisticRegression, Ridge
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.svm import SVC, SVR
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor


ModelBuilder = Callable[[dict[str, Any], int], Any]


class UnsupportedModelError(ValueError):
    pass


@dataclass(frozen=True)
class ModelSpec:
    model_id: str
    display_name_cn: str
    task_type: str
    family: str
    builder: ModelBuilder
    default_search_space: dict[str, dict[str, list[Any]]]
    dependency_requirement: Optional[str] = None
    supports_probability: bool = False
    supports_decision_function: bool = False
    supports_feature_importance: bool = False
    memory_level: str = "medium"
    training_cost_level: str = "medium"
    deployment_size_estimate: str = "medium"
    recommended_dataset_size: str = "small_to_medium"

    @property
    def available(self) -> bool:
        return self.dependency_requirement is None or find_spec(self.dependency_requirement) is not None

    @property
    def dependency_status(self) -> str:
        return "available" if self.available else "missing"

    @property
    def excluded_reason(self) -> Optional[str]:
        if self.available:
            return None
        return f"缺少可选依赖：{self.dependency_requirement}"

    @property
    def display_name(self) -> str:
        """Backward-compatible display-name alias."""
        return self.display_name_cn

    def to_capability(self) -> dict[str, Any]:
        return {
            "model_id": self.model_id,
            "display_name_cn": self.display_name_cn,
            "task_type": self.task_type,
            "family": self.family,
            "available": self.available,
            "dependency_requirement": self.dependency_requirement,
            "dependency_status": self.dependency_status,
            "supports_probability": self.supports_probability,
            "supports_decision_function": self.supports_decision_function,
            "supports_feature_importance": self.supports_feature_importance,
            "memory_level": self.memory_level,
            "training_cost_level": self.training_cost_level,
            "deployment_size_estimate": self.deployment_size_estimate,
            "recommended_dataset_size": self.recommended_dataset_size,
            "excluded_reason": self.excluded_reason,
        }


def _simple(factory):
    return lambda params, random_seed: factory(**params)


def _seeded(factory, **fixed):
    return lambda params, random_seed: factory(random_state=random_seed, **fixed, **params)


def _xgb_classifier(params: dict[str, Any], random_seed: int):
    if find_spec("xgboost") is None:
        raise UnsupportedModelError("XGBoost依赖未安装。")
    from xgboost import XGBClassifier
    return XGBClassifier(random_state=random_seed, n_jobs=1, eval_metric="logloss", verbosity=0, **params)


def _xgb_regressor(params: dict[str, Any], random_seed: int):
    if find_spec("xgboost") is None:
        raise UnsupportedModelError("XGBoost依赖未安装。")
    from xgboost import XGBRegressor
    return XGBRegressor(random_state=random_seed, n_jobs=1, objective="reg:squarederror", verbosity=0, **params)


def _spaces(quick=None, standard=None):
    return {"quick": quick or {}, "standard": standard if standard is not None else (quick or {})}


MODEL_REGISTRY: dict[str, dict[str, ModelSpec]] = {
    "classification": {
        "logistic_regression": ModelSpec("logistic_regression", "逻辑回归分类器", "classification", "linear", _seeded(LogisticRegression, max_iter=1000), _spaces({"C": [1.0]}, {"C": [0.1, 1.0, 10.0]}), supports_probability=True, supports_decision_function=True, memory_level="low", training_cost_level="low", deployment_size_estimate="small", recommended_dataset_size="all"),
        "decision_tree_classifier": ModelSpec("decision_tree_classifier", "决策树分类器", "classification", "tree", _seeded(DecisionTreeClassifier), _spaces({"max_depth": [6]}, {"max_depth": [3, 6, None], "min_samples_leaf": [1, 3]}), supports_probability=True, supports_feature_importance=True, memory_level="low", training_cost_level="low", deployment_size_estimate="small"),
        "random_forest": ModelSpec("random_forest", "随机森林分类器", "classification", "ensemble", _seeded(RandomForestClassifier, n_jobs=1), _spaces({"n_estimators": [50], "max_depth": [8]}, {"n_estimators": [50, 100], "max_depth": [8, None], "min_samples_leaf": [1, 3]}), supports_probability=True, supports_feature_importance=True, memory_level="medium", training_cost_level="medium", deployment_size_estimate="medium"),
        "svm": ModelSpec("svm", "支持向量机分类器", "classification", "kernel", _seeded(SVC, probability=False), _spaces({"C": [1.0], "kernel": ["rbf"]}, {"C": [0.5, 1.0, 2.0], "kernel": ["linear", "rbf"]}), supports_decision_function=True, memory_level="medium", training_cost_level="high", deployment_size_estimate="medium", recommended_dataset_size="small_to_medium"),
        "knn_classifier": ModelSpec("knn_classifier", "K近邻分类器", "classification", "neighbor", _simple(KNeighborsClassifier), _spaces({"n_neighbors": [5]}, {"n_neighbors": [3, 5, 9], "weights": ["uniform", "distance"]}), supports_probability=True, memory_level="high", training_cost_level="low", deployment_size_estimate="large", recommended_dataset_size="small_to_medium"),
        "gaussian_nb": ModelSpec("gaussian_nb", "高斯朴素贝叶斯分类器", "classification", "bayesian", _simple(GaussianNB), _spaces({}, {"var_smoothing": [1e-9, 1e-8, 1e-7]}), supports_probability=True, memory_level="low", training_cost_level="low", deployment_size_estimate="small", recommended_dataset_size="all"),
        "gradient_boosting_classifier": ModelSpec("gradient_boosting_classifier", "梯度提升分类器", "classification", "boosting", _seeded(GradientBoostingClassifier), _spaces({"n_estimators": [50], "learning_rate": [0.1]}, {"n_estimators": [50, 100], "learning_rate": [0.05, 0.1], "max_depth": [2, 3]}), supports_probability=True, supports_feature_importance=True, memory_level="medium", training_cost_level="medium", deployment_size_estimate="medium"),
        "xgboost_classifier": ModelSpec("xgboost_classifier", "XGBoost分类器", "classification", "boosting", _xgb_classifier, _spaces({"n_estimators": [50], "max_depth": [4], "learning_rate": [0.1]}, {"n_estimators": [50, 100], "max_depth": [3, 6], "learning_rate": [0.05, 0.1]}), dependency_requirement="xgboost", supports_probability=True, supports_feature_importance=True, memory_level="medium", training_cost_level="high", deployment_size_estimate="medium"),
    },
    "regression": {
        "linear_regression": ModelSpec("linear_regression", "线性回归", "regression", "linear", _simple(LinearRegression), _spaces(), memory_level="low", training_cost_level="low", deployment_size_estimate="small", recommended_dataset_size="all"),
        "ridge": ModelSpec("ridge", "岭回归", "regression", "linear", _simple(Ridge), _spaces({"alpha": [1.0]}, {"alpha": [0.1, 1.0, 10.0]}), memory_level="low", training_cost_level="low", deployment_size_estimate="small", recommended_dataset_size="all"),
        "decision_tree_regressor": ModelSpec("decision_tree_regressor", "决策树回归器", "regression", "tree", _seeded(DecisionTreeRegressor), _spaces({"max_depth": [6]}, {"max_depth": [3, 6, None], "min_samples_leaf": [1, 3]}), supports_feature_importance=True, memory_level="low", training_cost_level="low", deployment_size_estimate="small"),
        "random_forest_regressor": ModelSpec("random_forest_regressor", "随机森林回归器", "regression", "ensemble", _seeded(RandomForestRegressor, n_jobs=1), _spaces({"n_estimators": [50], "max_depth": [8]}, {"n_estimators": [50, 100], "max_depth": [8, None], "min_samples_leaf": [1, 3]}), supports_feature_importance=True, memory_level="medium", training_cost_level="medium", deployment_size_estimate="medium"),
        "svr": ModelSpec("svr", "支持向量回归器", "regression", "kernel", _simple(SVR), _spaces({"C": [1.0], "kernel": ["rbf"]}, {"C": [0.5, 1.0, 2.0], "epsilon": [0.05, 0.1]}), memory_level="medium", training_cost_level="high", deployment_size_estimate="medium", recommended_dataset_size="small_to_medium"),
        "knn_regressor": ModelSpec("knn_regressor", "K近邻回归器", "regression", "neighbor", _simple(KNeighborsRegressor), _spaces({"n_neighbors": [5]}, {"n_neighbors": [3, 5, 9], "weights": ["uniform", "distance"]}), memory_level="high", training_cost_level="low", deployment_size_estimate="large", recommended_dataset_size="small_to_medium"),
        "gradient_boosting_regressor": ModelSpec("gradient_boosting_regressor", "梯度提升回归器", "regression", "boosting", _seeded(GradientBoostingRegressor), _spaces({"n_estimators": [50], "learning_rate": [0.1]}, {"n_estimators": [50, 100], "learning_rate": [0.05, 0.1], "max_depth": [2, 3]}), supports_feature_importance=True, memory_level="medium", training_cost_level="medium", deployment_size_estimate="medium"),
        "xgboost_regressor": ModelSpec("xgboost_regressor", "XGBoost回归器", "regression", "boosting", _xgb_regressor, _spaces({"n_estimators": [50], "max_depth": [4], "learning_rate": [0.1]}, {"n_estimators": [50, 100], "max_depth": [3, 6], "learning_rate": [0.05, 0.1]}), dependency_requirement="xgboost", supports_feature_importance=True, memory_level="medium", training_cost_level="high", deployment_size_estimate="medium"),
    },
}


def list_model_specs(task_type: Optional[str] = None, available_only: bool = False) -> list[ModelSpec]:
    groups = [MODEL_REGISTRY.get(task_type, {})] if task_type else MODEL_REGISTRY.values()
    values = [spec for group in groups for spec in group.values()]
    return [spec for spec in values if spec.available or not available_only]


def get_model_spec(model_id: str, task_type: Optional[str] = None) -> ModelSpec:
    if task_type is not None:
        try:
            return MODEL_REGISTRY[task_type][model_id]
        except KeyError as exc:
            raise UnsupportedModelError(f"Registry中不存在模型：task={task_type}, model={model_id}") from exc
    for group in MODEL_REGISTRY.values():
        if model_id in group:
            return group[model_id]
    raise UnsupportedModelError(f"Registry中不存在模型：model={model_id}")


def build_model(model_id: str, task_type: str, params: Optional[dict[str, Any]] = None, random_seed: int = 42):
    spec = get_model_spec(model_id, task_type)
    if not spec.available:
        raise UnsupportedModelError(spec.excluded_reason or f"模型不可用：{model_id}")
    return spec.builder(params or {}, random_seed)


SUPPORTED_MODELS = {
    task_type: {model_id for model_id, spec in models.items() if spec.available}
    for task_type, models in MODEL_REGISTRY.items()
}
