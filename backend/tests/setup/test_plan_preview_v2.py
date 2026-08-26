import pytest

from app.setup.plan_preview import SetupV2ValidationError, build_plan_preview_v2
from app.setup.rule_review import build_ai_review
from tests.setup.factories import make_classification_summary, make_request, user_decision


def test_ai_auto_uses_planner_for_unlocked_experiment_fields() -> None:
    preview = build_plan_preview_v2(make_classification_summary(), make_request("ai_auto"))

    assert preview.constraint_valid is True
    assert preview.decisions["target"].source == "user"
    assert preview.decisions["target"].locked is True
    for field in ("metric", "validation", "models", "search_budget"):
        assert preview.decisions[field].source == "planner"
        assert preview.decisions[field].locked is False
    assert preview.decisions["metric"].value == "macro_f1"
    assert preview.decisions["search_budget"].value == "standard"


def test_hybrid_automatically_locks_explicit_user_values() -> None:
    request = make_request("hybrid", {
        "metric": user_decision("macro_f1", "少数类别召回更重要，用户指定 Macro F1。"),
        "validation": user_decision("group_k_fold", "按患者分组验证，避免同一患者数据泄漏。"),
        "group": user_decision("patient_id", "patient_id 表示独立患者。"),
        "models": user_decision(["logistic_regression", "random_forest"], "用户限定可解释基线与树模型。"),
        "search_budget": user_decision("quick", "先进行快速可行性验证。"),
    })

    preview = build_plan_preview_v2(make_classification_summary(), request)

    assert preview.constraint_valid is True
    for field in ("metric", "validation", "models", "search_budget"):
        assert preview.decisions[field].source == "user"
        assert preview.decisions[field].locked is True
    assert preview.decisions["validation"].value == "group_k_fold"


def test_expert_missing_key_configuration_is_rejected_without_autofill() -> None:
    with pytest.raises(SetupV2ValidationError) as error:
        build_plan_preview_v2(make_classification_summary(), make_request("expert"))

    assert set(error.value.fields) == {"metric", "validation", "models", "search_budget"}
    assert "不会自动补齐" in str(error.value)


def test_expert_accepts_complete_user_configuration() -> None:
    request = make_request("expert", {
        "metric": user_decision("f1"),
        "validation": user_decision("stratified_k_fold"),
        "models": user_decision(["logistic_regression", "random_forest"]),
        "search_budget": user_decision("standard"),
    })

    preview = build_plan_preview_v2(make_classification_summary(), request)

    assert preview.constraint_valid is True
    assert all(preview.decisions[field].locked for field in ("metric", "validation", "models", "search_budget"))


def test_all_required_experiment_decisions_have_traceable_chinese_reasons() -> None:
    preview = build_plan_preview_v2(make_classification_summary(), make_request("hybrid"))

    assert set(preview.decisions) == {
        "target", "task_type", "group", "positive_class", "features", "metric", "validation", "models", "search_budget", "resource_constraints"
    }
    assert all(item.source in {"user", "planner", "default"} for item in preview.decisions.values())
    assert all(item.reason for item in preview.decisions.values())
    assert all(any("\u4e00" <= char <= "\u9fff" for char in item.reason) for item in preview.decisions.values())
    plan_reasons = [
        *preview.plan.reasons,
        *preview.plan.task.reasons,
        *preview.plan.metric.reasons,
        *preview.plan.validation.reasons,
        *[reason for model in preview.plan.models.included for reason in model.reasons],
    ]
    assert all(any("\u4e00" <= char <= "\u9fff" for char in item.message) for item in plan_reasons)


def test_target_must_be_confirmed_by_user_in_every_mode() -> None:
    request = make_request("ai_auto")
    request.field_decisions = {}

    with pytest.raises(SetupV2ValidationError) as error:
        build_plan_preview_v2(make_classification_summary(), request)

    assert error.value.fields == ["target"]


def test_suspected_group_column_requires_explicit_semantic_confirmation() -> None:
    request = make_request("ai_auto")
    del request.field_decisions["group"]

    with pytest.raises(SetupV2ValidationError) as error:
        build_plan_preview_v2(make_classification_summary(), request)

    assert error.value.fields == ["group"]
    assert "疑似分组字段" in str(error.value)


def test_input_objects_are_not_modified() -> None:
    summary = make_classification_summary()
    request = make_request("hybrid", {"metric": user_decision("f1")})
    before_summary = summary.model_dump()
    before_request = request.model_dump()

    build_plan_preview_v2(summary, request)

    assert summary.model_dump() == before_summary
    assert request.model_dump() == before_request


def test_feature_and_resource_decisions_remain_user_locked_end_to_end() -> None:
    request = make_request("hybrid", {
        "features": user_decision(["feature"], "用户手动选择特征集合。", locked=True),
        "resource_constraints": user_decision({
            "flash_limit_enabled": True,
            "flash_limit_kb": 512,
            "ram_limit_enabled": False,
            "ram_limit_kb": None,
        }, "用户设置医疗设备 Flash 部署上限。", locked=True),
    })

    preview = build_plan_preview_v2(make_classification_summary(), request)

    assert preview.plan.feature_columns == ["feature"]
    assert preview.decisions["features"].source == "user"
    assert preview.decisions["features"].locked is True
    assert preview.plan.resource_constraints.flash_limit_kb == 512
    assert preview.plan.resource_constraints.ram_limit_enabled is False
    assert preview.decisions["resource_constraints"].source == "user"
    assert preview.decisions["resource_constraints"].locked is True


def test_numeric_target_can_be_explicitly_overridden_to_regression() -> None:
    summary = make_classification_summary()
    summary.preview = [
        {**row, "target": index % 2}
        for index, row in enumerate(summary.preview)
    ]
    target = next(item for item in summary.column_summaries if item.name == "target")
    target.dtype = "int"
    request = make_request("hybrid", {
        "task_type": user_decision("regression", "用户确认数值目标应按回归解释。"),
    })
    request.review = build_ai_review(summary)
    request.field_decisions.pop("positive_class")

    preview = build_plan_preview_v2(summary, request)

    assert preview.plan.task.task_type == "regression"
    assert preview.task_type.display_value == "回归"
    assert preview.task_type.source == "user"
    assert preview.decisions["positive_class"].value is None


def test_incompatible_task_override_is_rejected() -> None:
    request = make_request("hybrid", {
        "task_type": user_decision("regression", "用户尝试覆盖任务类型。"),
    })

    with pytest.raises(SetupV2ValidationError) as error:
        build_plan_preview_v2(make_classification_summary(), request)

    assert error.value.fields == ["task_type"]
