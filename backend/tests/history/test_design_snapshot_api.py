from fastapi import HTTPException

from app.api import routes_history
from app.history.schemas import ExperimentDesignSnapshot


class SnapshotService:
    def __init__(self, value):
        self.value = value

    def build_design_snapshot(self, _run_id):
        return self.value


def test_design_snapshot_route_returns_partial_snapshot(monkeypatch):
    value = ExperimentDesignSnapshot(
        run_id="run-legacy",
        available=False,
        status="completed",
        limitations=["历史证据不完整。"],
    )
    monkeypatch.setattr(routes_history, "_service", lambda: SnapshotService(value))

    response = routes_history.get_experiment_design_snapshot("run-legacy")

    assert response.available is False
    assert response.read_only is True


def test_design_snapshot_route_returns_404_only_when_run_missing(monkeypatch):
    monkeypatch.setattr(routes_history, "_service", lambda: SnapshotService(None))

    try:
        routes_history.get_experiment_design_snapshot("missing")
    except HTTPException as exc:
        assert exc.status_code == 404
    else:
        raise AssertionError("missing run must return 404")
