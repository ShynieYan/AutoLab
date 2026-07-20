from typing import Sequence

import numpy as np


def deterministic_sample_positions(count: int, limit: int = 1500, random_seed: int = 42) -> list[int]:
    if count < 0 or limit < 1:
        raise ValueError("count must be non-negative and limit must be positive")
    if count <= limit:
        return list(range(count))
    rng = np.random.RandomState(random_seed)
    return sorted(int(value) for value in rng.choice(count, size=limit, replace=False))


def deterministic_curve_indices(count: int, limit: int = 10000) -> list[int]:
    if count < 0 or limit < 2:
        raise ValueError("count must be non-negative and limit must be at least two")
    if count <= limit:
        return list(range(count))
    indices = np.linspace(0, count - 1, num=limit, dtype=int)
    return sorted(set(int(value) for value in indices) | {0, count - 1})


def take_positions(values: Sequence, positions: list[int]) -> list:
    return [values[position] for position in positions]
