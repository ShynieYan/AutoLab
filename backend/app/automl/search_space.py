from itertools import product
from typing import Any

from app.automl.model_registry import get_model_spec


def iter_param_grid(model_id: str, task_type: str, budget: str) -> list[dict[str, Any]]:
    if budget == "deep":
        raise ValueError("Deep search budget is not executable in P1.6; choose Quick or Standard.")
    spec = get_model_spec(model_id, task_type)
    grid = spec.default_search_space.get(budget)
    if grid is None:
        grid = spec.default_search_space["quick"]

    if not grid:
        return [{}]

    keys = list(grid.keys())
    values = [grid[key] for key in keys]
    return [
        dict(zip(keys, combination))
        for combination in product(*values)
    ]
