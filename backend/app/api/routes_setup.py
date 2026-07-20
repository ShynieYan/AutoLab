from fastapi import APIRouter, HTTPException

from app.setup.dataset_context import DatasetContextNotFoundError, load_dataset_summary
from app.setup.rule_review import build_ai_review
from app.setup.schemas import AIReview, SetupReviewRequest


router = APIRouter()


@router.post("/review", response_model=AIReview)
def review_dataset_for_experiment(request: SetupReviewRequest) -> AIReview:
    try:
        summary = load_dataset_summary(request.dataset_id)
    except DatasetContextNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return build_ai_review(summary)

