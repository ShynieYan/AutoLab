import json

from app.setup.schemas import AIReview, PlanPreviewV2
from app.setup.plan_preview import build_plan_preview_v2
from app.setup.rule_review import build_ai_review
from tests.setup.factories import make_classification_summary, make_request


def test_ai_review_json_round_trip_preserves_chinese_text() -> None:
    review = build_ai_review(make_classification_summary())
    serialized = review.model_dump_json()
    restored = AIReview.model_validate_json(serialized)

    assert restored == review
    assert "类别分布不均衡" in json.dumps(review.model_dump(mode="json"), ensure_ascii=False)


def test_plan_preview_v2_json_round_trip_preserves_decision_sources() -> None:
    preview = build_plan_preview_v2(make_classification_summary(), make_request("ai_auto"))
    restored = PlanPreviewV2.model_validate_json(preview.model_dump_json())

    assert restored == preview
    assert restored.decisions["target"].source == "user"
    assert restored.decisions["metric"].source == "planner"

