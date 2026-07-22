from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Literal
from app.delivery.code_preview_service import default_code_preview_service
from app.delivery.schemas import DeploymentCodePreview
router=APIRouter()
class CreatePreview(BaseModel): target:Literal["python","c-interface","both"]="both"; include_notes:bool=True
@router.get("/exports/{export_id}/code-previews",response_model=list[DeploymentCodePreview])
def list_previews(export_id:str):
 try:return default_code_preview_service.list_for_export(export_id)
 except KeyError as e:raise HTTPException(404,detail=str(e)) from e
@router.post("/exports/{export_id}/code-preview",response_model=DeploymentCodePreview)
def create(export_id:str,body:CreatePreview):
 try:return default_code_preview_service.create(export_id,body.target,body.include_notes)
 except KeyError as e:raise HTTPException(409,detail=str(e)) from e
 except ValueError as e:raise HTTPException(422,detail=str(e)) from e
@router.get("/code-previews/{preview_id}",response_model=DeploymentCodePreview)
def get(preview_id:str):
 value=default_code_preview_service.get(preview_id)
 if value is None:raise HTTPException(404,detail="Code Preview does not exist.")
 return value
@router.get("/code-previews/{preview_id}/download")
def download(preview_id:str):
 path=default_code_preview_service.archive(preview_id)
 if path is None:raise HTTPException(404,detail="Code Preview does not exist.")
 return FileResponse(path,filename=f"{preview_id}.zip",media_type="application/zip")
