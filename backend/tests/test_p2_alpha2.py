import json

import pytest

from app.advisor.schemas import CandidateDraftRequest, ProposedChange, SuggestionRequest
from app.advisor.service import ExperimentAdvisorService, SuggestionError
from app.run.store import PersistentRunStore
from app.setup.confirmation import ConfirmedPlanStore
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.plan_store import PersistentConfirmedPlanStore
from app.setup.schemas import PlanConfirmRequest
from app.setup.rule_review import build_ai_review
from tests.analyst.factories import make_result
from tests.setup.factories import make_classification_summary, make_request, user_decision


@pytest.fixture
def advisor_context(tmp_path, monkeypatch):
    import app.advisor.service as module
    summary = make_classification_summary(False)
    plans = ConfirmedPlanStore(PersistentConfirmedPlanStore(tmp_path / "plans"))
    request = make_request("hybrid", {"metric": user_decision("accuracy", locked=True)})
    request.review = build_ai_review(summary)
    preview = plans.register_preview(build_plan_preview_v2(summary, request), request, resolve_preview_constraints(summary, request))
    confirmed = plans.confirm(preview.plan_id, PlanConfirmRequest(revision=preview.revision))
    runs = PersistentRunStore(tmp_path / "runs")
    record = runs.create_run("advisor-source", plan_id=confirmed.plan_id, plan_revision=confirmed.revision,
        control_mode="hybrid", confirmed_at=confirmed.confirmed_at, confirmed_plan_snapshot=confirmed,
        experiment_plan_snapshot=confirmed.experiment_plan)
    runs.set_result(record.run_id, make_result())
    monkeypatch.setattr(module, "default_run_store", runs)
    monkeypatch.setattr(module, "confirmed_plan_store", plans)
    monkeypatch.setattr(module, "load_dataset_summary", lambda _: summary)
    return ExperimentAdvisorService(tmp_path / "suggestions"), record, summary


def test_rule_suggestion_is_structured_and_never_executable(advisor_context):
    service, record, _ = advisor_context
    value = service.generate(record.run_id, SuggestionRequest(mode="rule", experiment_goal="improve validation"))
    assert value.schema_version == "1.0" and value.can_create_draft
    assert all(change.executable is False for change in value.proposed_changes)
    assert "raw" not in json.dumps(service._safe_context(record, None)).lower()
    assert "source_path" not in json.dumps(service._safe_context(record, None)).lower()


def test_llm_unavailable_falls_back_to_rule(advisor_context, monkeypatch):
    import app.advisor.service as module
    from types import SimpleNamespace
    monkeypatch.setattr(module.default_llm_service, "view", lambda: SimpleNamespace(effective_mode="rule_fallback", provider_type="deepseek_glm", model="test"))
    service, record, _ = advisor_context
    value = service.generate(record.run_id, SuggestionRequest(mode="llm"))
    assert value.fallback_reason and value.llm_usage["used"] is False


def test_forbidden_and_locked_changes_are_blocked(advisor_context):
    service, record, _ = advisor_context
    suggestion = service.generate(record.run_id, SuggestionRequest())
    with pytest.raises(SuggestionError) as forbidden:
        service.create_candidate(suggestion.suggestion_id, CandidateDraftRequest(overrides={"target": "other"}))
    assert forbidden.value.code == "FORBIDDEN_CHANGE"
    metric = ProposedChange(change_id="metric", field="metric", operation="replace", proposed_value="f1", reason="test lock")
    service._save(suggestion.model_copy(update={"proposed_changes": [metric]}))
    with pytest.raises(SuggestionError) as locked:
        service.create_candidate(suggestion.suggestion_id, CandidateDraftRequest(selected_change_ids=["metric"]))
    assert locked.value.code == "LOCKED_FIELD"


def test_legal_non_plan_advice_enters_plan_preview_without_run(advisor_context):
    service, record, _ = advisor_context
    suggestion = service.generate(record.run_id, SuggestionRequest())
    deployment = next(change for change in suggestion.proposed_changes if change.field == "deployment_validation")
    response = service.create_candidate(suggestion.suggestion_id, CandidateDraftRequest(selected_change_ids=[deployment.change_id]))
    assert response.next_step == "plan_preview" and response.executable is False
    assert response.preview["status"] == "draft"
    assert response.preview["plan_id"]


def test_validator_rejects_unknown_change_field():
    with pytest.raises(ValueError):
        ProposedChange(change_id="bad", field="target", operation="replace", reason="unsafe")


def test_legacy_run_without_confirmed_plan_gets_read_only_suggestion(tmp_path, monkeypatch):
    import app.advisor.service as module
    runs = PersistentRunStore(tmp_path / "legacy-runs")
    record = runs.create_run("p16-history")
    monkeypatch.setattr(module, "default_run_store", runs)
    service = ExperimentAdvisorService(tmp_path / "legacy-suggestions")
    value = service.generate(record.run_id, SuggestionRequest(mode="rule"))
    assert value.status == "draft" and value.can_create_draft is False
    assert any("缺少已确认方案" in risk for risk in value.risks)
    with pytest.raises(SuggestionError) as error:
        service.create_candidate(value.suggestion_id, CandidateDraftRequest())
    assert error.value.code == "SUGGESTION_REJECTED"


def test_deepseek_aliases_and_risk_objects_are_normalized():
    raw = {"observations": [{"kind": "observed_fact", "message": "事实", "evidence": "results_summary"}],
        "risks": [{"description": "小样本风险"}],
        "proposed_changes": [{"change_id": "one", "field": "validation", "operation": "modify", "proposed_value": "k_fold", "reason": "复核", "evidence": "results_summary"}]}
    changes, observations, risks = ExperimentAdvisorService._validate_llm_content(raw)
    assert changes[0].operation == "replace" and changes[0].evidence == ["results_summary"]
    assert observations[0].evidence == ["results_summary"] and risks == ["小样本风险"]
