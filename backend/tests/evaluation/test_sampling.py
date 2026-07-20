from app.evaluation.sampling import deterministic_curve_indices, deterministic_sample_positions


def test_regression_sampling_is_limited_and_repeatable() -> None:
    first = deterministic_sample_positions(5000, 1500, 42)
    assert len(first) == 1500
    assert first == deterministic_sample_positions(5000, 1500, 42)


def test_curve_sampling_preserves_endpoints() -> None:
    positions = deterministic_curve_indices(20000, 10000)
    assert positions[0] == 0
    assert positions[-1] == 19999
    assert len(positions) <= 10000
