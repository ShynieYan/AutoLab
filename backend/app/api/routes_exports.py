from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from app.delivery.export_service import ModelExportRecord, default_model_export_service
from app.delivery.schemas import DeploymentValidationArtifact, ModelPackageManifest


router = APIRouter()


@router.get("/runs/{run_id}/exports", response_model=list[ModelExportRecord], response_model_exclude={"__all__": {"package_path", "manifest_path", "deployment_validation_path"}})
def list_run_exports(run_id: str):
    return default_model_export_service.list_for_run(run_id)


@router.post("/runs/{run_id}/models/{model_id}/exports", response_model=ModelExportRecord, response_model_exclude={"package_path", "manifest_path", "deployment_validation_path"})
def create_export(run_id: str, model_id: str):
    try:
        return default_model_export_service.create(run_id, model_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/exports/{export_id}", response_model=ModelExportRecord, response_model_exclude={"package_path", "manifest_path", "deployment_validation_path"})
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


@router.get("/runs/{run_id}/delivery/model-packages/{export_id}/download")
def download_model_package(run_id: str, export_id: str):
    try:
        record, files = default_model_export_service.download_files(run_id, export_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=410, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, arcname=path.name)
    buffer.seek(0)
    return StreamingResponse(
        buffer, media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{record.file_name}"'},
    )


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
