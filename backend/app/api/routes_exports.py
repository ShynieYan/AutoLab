from fastapi import APIRouter, HTTPException

from app.delivery.export_service import ModelExportRecord, default_model_export_service
from app.delivery.schemas import DeploymentValidationArtifact, ModelPackageManifest


router = APIRouter()


@router.get("/runs/{run_id}/exports", response_model=list[ModelExportRecord])
def list_run_exports(run_id: str):
    return default_model_export_service.list_for_run(run_id)


@router.post("/runs/{run_id}/models/{model_id}/exports", response_model=ModelExportRecord)
def create_export(run_id: str, model_id: str):
    try:
        return default_model_export_service.create(run_id, model_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/exports/{export_id}", response_model=ModelExportRecord)
def get_export(export_id: str):
    value = default_model_export_service.get(export_id)
    if value is None:
        raise HTTPException(status_code=404, detail="Export does not exist.")
    return value


@router.get("/exports/{export_id}/manifest", response_model=ModelPackageManifest)
def get_manifest(export_id: str):
    value = default_model_export_service.manifest(export_id)
    if value is None:
        raise HTTPException(status_code=404, detail="Export does not exist.")
    return value


@router.post("/exports/{export_id}/validate")
def validate_export(export_id: str):
    try:
        return {"valid": default_model_export_service.validate(export_id)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Export does not exist.") from exc


@router.post("/exports/{export_id}/deployment-validation", response_model=DeploymentValidationArtifact)
def create_deployment_validation(export_id: str):
    try:
        return default_model_export_service.deployment_validation(export_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Export does not exist.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/exports/{export_id}/deployment-validation", response_model=DeploymentValidationArtifact)
def get_deployment_validation(export_id: str):
    value = default_model_export_service.get_deployment_validation(export_id)
    if value is None:
        raise HTTPException(status_code=404, detail="Deployment validation is not available.")
    return value
