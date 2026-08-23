import html, json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
from typing import Optional
import re

from app.core.config import REPORTS_DIR
from app.delivery.export_service import ModelExportService, default_model_export_service
from app.delivery.lineage import LineageService
from app.delivery.schemas import AlgorithmReportManifest, EntityReference
from app.evaluation.store import PersistentEvaluationArtifactStore, default_evaluation_artifact_store
from app.run.store import PersistentRunStore, default_run_store
from app.llm.schemas import SafeDraftRequest
from app.llm.service import default_llm_service
from app.advisor.service import default_advisor_service
from app.automl.model_registry import get_model_spec

LIMITATIONS=["Alpha 报告，仅供算法实验审查与人工确认。","本报告不代表临床有效性。","本报告不代表监管合规。","本报告不代表目标设备实测通过；主机测量不能替代设备验证。"]
_SENSITIVE_KEY = __import__("re").compile(r"(^|_)(raw|csv|patient|subject_id|medical_record|api_key|file_content)(_|$)", __import__("re").I)
_SAFE_REPORT_ID=re.compile(r"^report_[a-f0-9]{32}$")
_LOCAL_PATH=re.compile(r"(?:[A-Za-z]:[\\/]|/(?:home|Users|workspace|tmp)/)[^\s\"']+")

class AlgorithmReportService:
    def __init__(self,run_store:PersistentRunStore=default_run_store,root:Path=REPORTS_DIR,exports:ModelExportService=default_model_export_service,artifacts:PersistentEvaluationArtifactStore=default_evaluation_artifact_store):
        self.run_store,self.root,self.exports,self.artifacts=run_store,root,exports,artifacts
        self.lineage=LineageService(run_store)

    def create(self,run_id:str,fmt:str="html",include_llm_draft:bool=False,sections:Optional[list[str]]=None,language:str="zh-CN"):
        if fmt not in {"html","markdown","json"}: raise ValueError("Unsupported report format.")
        record=self.run_store.get_run(run_id)
        if record is None: raise KeyError("Run does not exist.")
        report_id="report_"+uuid4().hex; generated_at=datetime.now(timezone.utc)
        facts=self._facts(record); facts["basic"].update(report_id=report_id,generated_at=generated_at.isoformat())
        suggestions = default_advisor_service.list_for_run(run_id)
        if suggestions:
            facts["llm_experiment_suggestions"] = {
                "notice": "LLM 生成建议草稿，未经人工确认，不代表已执行。",
                "items": [{"suggestion_id": item.suggestion_id, "status": item.status, "created_at": item.created_at.isoformat(), "converted_to_draft": item.status == "converted", "subsequent_run": None} for item in suggestions],
            }
        requested={k:v for k,v in facts.items() if not sections or k in sections}
        requested["basic"],requested["limitations"]=facts["basic"],facts["limitations"]
        selected=self._sanitize(requested)
        generated_by="rule"
        if include_llm_draft:
            draft=default_llm_service.draft("report_text_draft",SafeDraftRequest(experiment_summary=selected.get("experiment"),evaluation_summary=selected.get("best_model_evaluation"),reproducibility_summary=selected.get("evidence_completeness"),deployment_summary=selected.get("advanced_evidence",{}).get("deployment_validation")))
            selected["llm_draft"]={"status":"draft_requires_human_confirmation","generated_by":draft.generated_by,"content":draft.content,"executable":False}
            generated_by="llm_draft" if draft.generated_by=="LLM draft" else "rule"
        content=self._render(selected,fmt,language)
        directory=self.root/report_id; directory.mkdir(parents=True,exist_ok=False); suffix={"html":"html","markdown":"md","json":"json"}[fmt]; path=directory/f"algorithm_report.{suffix}"; path.write_text(content,"utf-8")
        checksum=sha256(path.read_bytes()).hexdigest()
        manifest=AlgorithmReportManifest(report_id=report_id,run_id=run_id,source_entities=[EntityReference(entity_type="run",entity_id=run_id)],generated_at=generated_at,generated_by=generated_by,report_format=fmt,content_sections=selected,evidence_references=[],llm_usage={"requested":include_llm_draft,"status":"draft_requires_human_confirmation" if include_llm_draft else "not_used","effective_source":generated_by},limitations=LIMITATIONS,checksum=checksum,file_path=str(path),file_size_bytes=path.stat().st_size)
        (directory/"manifest.json").write_text(manifest.model_dump_json(indent=2),"utf-8")
        self.lineage._edge(EntityReference(entity_type="run",entity_id=run_id),EntityReference(entity_type="report",entity_id=report_id),"reported_as","Algorithm Report Export")
        return manifest

    def get(self,report_id):
        if not _SAFE_REPORT_ID.fullmatch(report_id): return None
        path=self.root/report_id/"manifest.json"
        try: return AlgorithmReportManifest.model_validate_json(path.read_text("utf-8")) if path.is_file() else None
        except (OSError,ValueError): return None

    def list_for_run(self,run_id):
        if self.run_store.get_run(run_id) is None: raise KeyError("Run does not exist.")
        values=[]
        if not self.root.exists(): return values
        for path in self.root.glob("report_*/manifest.json"):
            try:value=AlgorithmReportManifest.model_validate_json(path.read_text("utf-8"))
            except (OSError,ValueError):continue
            if value.run_id==run_id:values.append(value)
        return sorted(values,key=lambda item:item.generated_at,reverse=True)

    def _facts(self,r):
        meta=r.experiment_metadata; plan=r.experiment_plan_snapshot; repro=r.reproducibility; result=r.result
        exports=self.exports.list_for_run(r.run_id); package=self.exports.manifest(exports[0].export_id) if exports else None; deployment=self.exports.get_deployment_validation(exports[0].export_id) if exports else None
        artifact=self.artifacts.get_model_artifact(r.run_id,result.best_model) if result and result.best_model else None
        evidence_status=repro.evidence_status if repro else "evidence_insufficient"
        leaderboard=[]
        for item in result.ranking if result else []:
            leaderboard.append({
                "rank":item.rank,"model_id":item.model_id,"model_name":self._model_name(item.model_id),
                "metric":item.metric,"score":item.score,"fit_time_sec":item.fit_time_sec,
                "is_best":item.model_id==result.best_model,
            })
        evaluation=self._evaluation_summary(artifact,result.best_model if result else None)
        failed=[{"model_id":item.model_id,"model_name":self._model_name(item.model_id),"error":item.error} for item in result.failed_models] if result else []
        evidence=[
            {"label":"已确认方案","status":"recorded" if r.confirmed_plan_snapshot else "unavailable"},
            {"label":"实验计划","status":"recorded" if plan else "unavailable"},
            {"label":"最佳模型评估","status":"recorded" if artifact else "unavailable"},
            {"label":"复现证据","status":evidence_status},
            {"label":"模型交付包","status":"recorded" if package else "unavailable"},
            {"label":"部署验证","status":"recorded" if deployment else "unavailable"},
        ]
        return {
          "basic":{"run_id":r.run_id,"experiment_name":r.experiment_id,"schema_version":"2.0"},
          "experiment":{"status":r.status.value.lower(),"task_type":getattr(meta,"task_type",None),"dataset":getattr(meta,"dataset_id",None),"target":getattr(meta,"target",None),"group":getattr(meta,"group",None),"metric":getattr(meta,"metric",None),"validation":getattr(meta,"validation",None),"control_mode":r.control_mode,"execution_mode":r.execution_mode,"row_count":getattr(plan,"rows",None),"feature_count":len(getattr(plan,"feature_columns",[]) or [])},
          "leaderboard":{"best_model":getattr(result,"best_model",None),"rows":leaderboard},
          "best_model_evaluation":evaluation,
          "risks_and_failures":{"warnings":evaluation.get("warnings",[]),"failed_models":failed},
          "evidence_completeness":{"overall_status":evidence_status,"items":evidence,"limitations":list(getattr(repro,"limitations",[]) or [])},
          "advanced_evidence":{"confirmed_plan":r.confirmed_plan_snapshot.model_dump(mode="json") if r.confirmed_plan_snapshot else "evidence_insufficient","compiler_feedback":r.compile_feedback.model_dump(mode="json") if r.compile_feedback else "evidence_insufficient","lineage":self.lineage.graph(r.run_id).model_dump(mode="json"),"model_package":package.model_dump(mode="json") if package else {"status":"evidence_insufficient"},"deployment_validation":deployment.model_dump(mode="json") if deployment else {"status":"target_device_validation_required"}},
          "limitations":LIMITATIONS,
        }

    @staticmethod
    def _model_name(model_id):
        if not model_id:return "记录不可用"
        try:return get_model_spec(model_id).display_name_cn
        except Exception:return model_id

    @classmethod
    def _evaluation_summary(cls,artifact,model_id):
        if artifact is None:return {"status":"evidence_insufficient","model_id":model_id,"model_name":cls._model_name(model_id),"message":"最佳模型详细评估记录不可用。","warnings":[]}
        value={"status":"recorded","model_id":artifact.model_id,"model_name":cls._model_name(artifact.model_id),"task_type":artifact.task_type,"validation_strategy":artifact.validation_strategy,"primary_metric":artifact.primary_metric,"scalar_metrics":artifact.scalar_metrics,"prediction_coverage":artifact.prediction_coverage.model_dump(mode="json"),"warnings":[item.model_dump(mode="json") for item in artifact.warnings]}
        if artifact.classification:
            classification=artifact.classification
            value["classification"]={"metrics":{key:getattr(classification,key) for key in ("accuracy","precision","recall","f1","macro_precision","macro_recall","macro_f1","weighted_f1","roc_auc","pr_auc")},"confusion_matrix":classification.confusion_matrix.model_dump(mode="json"),"class_metrics":[item.model_dump(mode="json") for item in classification.class_metrics]}
        if artifact.regression:
            regression=artifact.regression
            value["regression"]={"metrics":{key:getattr(regression,key) for key in ("mae","mse","rmse","r2")},"sample_metadata":regression.sample_metadata.model_dump(mode="json")}
        return value

    @classmethod
    def _sanitize(cls,value):
        if isinstance(value,dict): return {key:cls._sanitize(item) for key,item in value.items() if not _SENSITIVE_KEY.search(key) and not key.casefold().endswith("_path")}
        if isinstance(value,list): return [cls._sanitize(item) for item in value]
        if isinstance(value,Path): return "[local-path-redacted]"
        if isinstance(value,str): return _LOCAL_PATH.sub("[local-path-redacted]",value)
        return value

    @classmethod
    def _render(cls,facts,fmt,language):
        if fmt=="json": return json.dumps({"schema_version":"1.0","language":language,"content_sections":facts,"limitations":LIMITATIONS},ensure_ascii=False,indent=2,default=str)
        blocks=[]
        for name,value in facts.items(): blocks.append(f"## {name}\n\n```json\n{json.dumps(value,ensure_ascii=False,indent=2,default=str)}\n```")
        md="# AutoLab 算法实验报告 — Alpha\n\n> 仅包含后端事实；如含 LLM 文案，其内容仅为草稿，必须人工确认。\n\n"+"\n\n".join(blocks)
        if fmt=="markdown": return md
        return cls._render_html(facts)

    @classmethod
    def _render_html(cls,facts):
        esc=lambda value:html.escape("记录不可用" if value is None or value=="" else str(value))
        basic,experiment=facts.get("basic",{}),facts.get("experiment",{}); leaderboard=facts.get("leaderboard",{}); evaluation=facts.get("best_model_evaluation",{}); risks=facts.get("risks_and_failures",{}); evidence=facts.get("evidence_completeness",{})
        summary_rows=f"<tr><th>Run ID</th><td>{esc(basic.get('run_id'))}</td></tr><tr><th>实验名称</th><td>{esc(basic.get('experiment_name'))}</td></tr><tr><th>任务类型</th><td>{esc(experiment.get('task_type'))}</td></tr><tr><th>数据集</th><td>{esc(experiment.get('dataset'))}</td></tr><tr><th>目标变量</th><td>{esc(experiment.get('target'))}</td></tr><tr><th>评价指标</th><td>{esc(experiment.get('metric'))}</td></tr><tr><th>验证策略</th><td>{esc(experiment.get('validation'))}</td></tr>"
        ranking_rows="".join(f"<tr><td>{esc(row.get('rank'))}</td><td>{esc(row.get('model_name'))}<small>{esc(row.get('model_id'))}</small></td><td>{esc(row.get('metric'))}</td><td class='number'>{cls._number(row.get('score'))}</td><td class='number'>{cls._number(row.get('fit_time_sec'))} s</td><td>{'最佳模型' if row.get('is_best') else ''}</td></tr>" for row in leaderboard.get("rows",[])) or "<tr><td colspan='6'>模型排行榜记录不可用。</td></tr>"
        metric_source=evaluation.get("classification",{}).get("metrics") or evaluation.get("regression",{}).get("metrics") or evaluation.get("scalar_metrics",{})
        metric_rows="".join(f"<tr><th>{esc(key)}</th><td class='number'>{cls._number(value)}</td></tr>" for key,value in metric_source.items() if value is not None) or "<tr><td>详细评估指标记录不可用。</td></tr>"
        coverage=evaluation.get("prediction_coverage",{}); coverage_text=f"{esc(coverage.get('predicted_count'))} / {esc(coverage.get('original_count'))}" if coverage else "记录不可用"
        warning_items="".join(f"<li>{esc(item.get('message'))}</li>" for item in risks.get("warnings",[])) or "<li>未记录评估风险。</li>"
        failed_items="".join(f"<li><strong>{esc(item.get('model_name'))}</strong>：{esc(item.get('error'))}</li>" for item in risks.get("failed_models",[])) or "<li>没有记录失败模型。</li>"
        evidence_rows="".join(f"<tr><th>{esc(item.get('label'))}</th><td><span class='status {esc(item.get('status'))}'>{cls._status_label(item.get('status'))}</span></td></tr>" for item in evidence.get("items",[]))
        limitations="".join(f"<li>{esc(item)}</li>" for item in facts.get("limitations",[]))
        return f"""<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>AutoLab 实验报告</title><style>:root{{--ink:#10213b;--muted:#5f7186;--line:#dbe5ed;--soft:#f5f8fb;--accent:#0c8f98}}*{{box-sizing:border-box}}body{{margin:0;background:#eef3f7;color:var(--ink);font:15px/1.6 system-ui,'Microsoft YaHei',sans-serif}}main{{max-width:1040px;margin:32px auto;padding:0 20px 48px}}header,section{{margin-bottom:18px;padding:24px;border:1px solid var(--line);border-radius:14px;background:white}}h1{{margin:4px 0;font-size:30px}}h2{{margin:0 0 14px;font-size:21px}}p,ul{{margin-top:8px}}.eyebrow{{color:var(--accent);font-size:12px;font-weight:800}}.notice{{color:#76531f;background:#fff8e8;border-left:4px solid #d99a36;padding:12px 14px}}.table-wrap{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;min-width:560px}}th,td{{padding:10px 12px;border-bottom:1px solid #e5ebf0;text-align:left;vertical-align:top}}th{{color:var(--muted);font-weight:700}}td small{{display:block;color:var(--muted)}}.number{{font-variant-numeric:tabular-nums;text-align:right}}.status{{display:inline-block;padding:2px 8px;border-radius:999px;background:#edf2f7;font-size:12px;font-weight:800}}.status.recorded,.status.complete{{color:#087a67;background:#e5f7f1}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}@media(max-width:700px){{main{{margin:16px auto;padding:0 10px 30px}}header,section{{padding:18px}}.grid{{grid-template-columns:1fr}}h1{{font-size:25px}}}}</style></head><body><main><header><span class='eyebrow'>AUTOLAB · 结构化实验报告</span><h1>{esc(basic.get('experiment_name'))}</h1><p>Run {esc(basic.get('run_id'))} · Report {esc(basic.get('report_id'))} · 生成时间 {esc(basic.get('generated_at'))}</p><div class='notice'>本报告仅整理本次运行已保存的实验事实，不代表临床有效性、监管合规或目标设备验证通过。</div></header><section><h2>实验摘要</h2><div class='table-wrap'><table>{summary_rows}</table></div></section><section><h2>模型性能与训练耗时</h2><p>训练耗时为本次记录的模型训练耗时，不是端到端运行耗时或设备性能。</p><div class='table-wrap'><table><thead><tr><th>排名</th><th>模型</th><th>主指标</th><th class='number'>分数</th><th class='number'>训练耗时</th><th>结果</th></tr></thead><tbody>{ranking_rows}</tbody></table></div></section><div class='grid'><section><h2>最佳模型评估</h2><p><strong>{esc(evaluation.get('model_name'))}</strong> · 预测覆盖 {coverage_text}</p><table>{metric_rows}</table></section><section><h2>风险与失败模型</h2><h3>评估风险</h3><ul>{warning_items}</ul><h3>失败模型</h3><ul>{failed_items}</ul></section></div><section><h2>证据完整度</h2><div class='table-wrap'><table>{evidence_rows}</table></div></section><section><h2>限制说明</h2><ul>{limitations}</ul></section></main></body></html>"""

    @staticmethod
    def _number(value):
        return "记录不可用" if not isinstance(value,(int,float)) else f"{value:.4f}"

    @staticmethod
    def _status_label(value):
        return {"recorded":"已记录","complete":"完整","partial":"部分缺失","unavailable":"记录不可用","evidence_insufficient":"证据不足"}.get(value,"记录不可用")

default_report_service=AlgorithmReportService()
