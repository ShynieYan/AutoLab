from typing import Literal, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.automl.model_registry import list_model_specs
from app.schemas.p0 import SettingsPreview

router = APIRouter()


@router.get("", response_model=SettingsPreview)
def get_settings() -> SettingsPreview:
    return SettingsPreview()


class ModelCapabilityResponse(BaseModel):
    schema_version: str = "1.0"
    models: list[dict]


@router.get("/model-capabilities", response_model=ModelCapabilityResponse)
def get_model_capabilities(
    task_type: Optional[Literal["classification", "regression"]] = Query(default=None),
) -> ModelCapabilityResponse:
    return ModelCapabilityResponse(models=[item.to_capability() for item in list_model_specs(task_type)])


@router.post("/test-connection")
def test_connection(settings: SettingsPreview) -> dict[str, str]:
    return {
        "status": "mock",
        "message": f"P0 placeholder only. Provider {settings.provider} was not contacted.",
    }
