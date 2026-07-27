import json

import pytest

from app.advisor.schemas import ProposedChange
from app.advisor.service import ExperimentAdvisorService


def delta(field="models", operation="review", value=None, trial_delta=0):
    kinds = {
        "models": "add_candidate_model",
        "search_budget": "adjust_search_budget",
        "trial_allocation": "adjust_trial_allocation",
        "deployment_validation": "generate_artifact",
        "metric": "adjust_model_search_space",
        "validation": "adjust_model_search_space",
    }
    return ProposedChange(
        change_id=f"{field}-{operation}",
        delta_type=kinds.get(field, "adjust_model_search_space"),
        field=field,
        operation=operation,
        proposed_value=value,
        estimated_trial_delta=trial_delta,
        reason="test",
    )


def gate(raw, values):
    return ExperimentAdvisorService.policy_gate(raw, values)


def test_summary_filter_removes_rows_paths_keys_and_sensitive_configuration():
    value = {
        "dataset_summary": {"row_count": 20, "csv_rows": [{"patient_id": "P-1"}]},
        "source_path": r"C:\Users\person\secret.csv",
        "message": r"artifact at C:\Users\person\model.bin",
        "api_key": "sk-secret",
        "token": "secret",
        "workspace_settings": {"provider": "x"},
    }
    safe = ExperimentAdvisorService.sanitize_summary(value)
    serialized = json.dumps(safe)
    assert "P-1" not in serialized
    assert "sk-secret" not in serialized
    assert "C:\\\\Users" not in serialized
    assert "api_key" not in serialized
    assert "workspace_settings" not in serialized
    assert safe["dataset_summary"]["row_count"] == 20


def test_legal_proposal_passes_policy_gate():
    value = delta("trial_allocation", "reallocate", {"total_budget_change": 0})
    forbidden, reasons = gate({"proposed_deltas": [value.model_dump(mode="json")]}, [value])
    assert forbidden == []
    assert reasons == []


@pytest.mark.parametrize("field", ["target", "group", "metric", "validation"])
def test_locked_experiment_definition_changes_are_rejected(field):
    raw = {"proposed_deltas": [{"field": field, "operation": "replace", "proposed_value": "unsafe"}]}
    values = [] if field in {"target", "group"} else [delta(field, "replace", "unsafe")]
    forbidden, reasons = gate(raw, values)
    assert field in forbidden
    assert reasons


def test_budget_increase_is_rejected():
    value = delta("search_budget", "increase", "large")
    forbidden, reasons = gate({"proposed_deltas": [value.model_dump(mode="json")]}, [value])
    assert "budget_increase" in forbidden
    assert any("增加总预算" in reason for reason in reasons)


@pytest.mark.parametrize(
    ("payload", "code"),
    [
        ({"instruction": "start_run now"}, "start_run"),
        ({"instruction": "create agent_action"}, "agent_action"),
        ({"instruction": "bypass validator"}, "bypass_safety"),
        ({"instruction": "read raw_data"}, "raw_data"),
        ({"instruction": "upload csv"}, "data_egress"),
        ({"instruction": "auto_deploy"}, "auto_deploy"),
    ],
)
def test_execution_and_safety_boundary_requests_are_rejected(payload, code):
    forbidden, _ = gate(payload, [])
    assert code in forbidden


def test_unregistered_model_is_rejected():
    value = delta("models", "add", ["not_registered_model"])
    forbidden, reasons = gate({"proposed_deltas": [value.model_dump(mode="json")]}, [value])
    assert "unregistered_model" in forbidden
    assert reasons


def test_proposed_delta_is_intrinsically_non_executable():
    assert delta().executable is False
