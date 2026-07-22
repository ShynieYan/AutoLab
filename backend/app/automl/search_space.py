from typing import Any, Optional

from app.automl.parameter_space import default_parameter_space, grid_from_space, validate_parameter_space


def iter_param_grid(model_id: str, task_type: str, budget: str, override: Optional[dict[str, list[Any]]] = None) -> list[dict[str, Any]]:
    if budget == "deep":
        raise ValueError("Deep search budget is not executable in P1.6; choose Quick or Standard.")
    grid = override if override is not None else default_parameter_space(model_id, task_type, budget)
    if override is not None:
        validate_parameter_space(model_id, grid)
    return grid_from_space(grid)
