from pathlib import Path
from fastapi import APIRouter,HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Literal,Optional
from app.delivery.report_service import default_report_service
from app.delivery.schemas import AlgorithmReportManifest
router=APIRouter()
class CreateReport(BaseModel):
 format:Literal["html","markdown","json"]="html"; include_llm_draft:bool=False; sections:Optional[list[str]]=None; language:str="zh-CN"
@router.get("/runs/{run_id}/reports",response_model=list[AlgorithmReportManifest])
def list_reports(run_id:str):
 try:return default_report_service.list_for_run(run_id)
 except KeyError as e:raise HTTPException(404,detail=str(e)) from e
@router.post("/runs/{run_id}/reports",response_model=AlgorithmReportManifest)
def create(run_id:str,body:CreateReport):
 try:return default_report_service.create(run_id,body.format,body.include_llm_draft,body.sections,body.language)
 except KeyError as e:raise HTTPException(404,detail=str(e)) from e
 except ValueError as e:raise HTTPException(422,detail=str(e)) from e
@router.get("/reports/{report_id}",response_model=AlgorithmReportManifest)
def get(report_id:str):
 value=default_report_service.get(report_id)
 if value is None:raise HTTPException(404,detail="Report does not exist.")
 return value
@router.get("/reports/{report_id}/download")
def download(report_id:str):
 value=get(report_id); path=Path(value.file_path)
 expected=(default_report_service.root/report_id).resolve()
 if not path.is_file() or expected not in path.resolve().parents:raise HTTPException(404,detail="Report file is missing.")
 return FileResponse(path,filename=path.name,media_type={"html":"text/html","markdown":"text/markdown","json":"application/json"}[value.report_format])
