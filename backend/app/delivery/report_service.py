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
        try: comparison=self.artifacts.get_comparison_summary(r.run_id)
        except (AttributeError, OSError, ValueError, TypeError): comparison=None
        evidence_status=repro.evidence_status if repro else "evidence_insufficient"
        leaderboard=[]
        if comparison:
            for item in comparison.rows:
                if item.status != "completed":
                    continue
                leaderboard.append({
                    "rank":item.rank,"model_id":item.model_id,"model_name":item.display_name,
                    "metric":item.primary_metric,"score":item.primary_score,"fit_time_sec":item.fit_time_sec,
                    "inference_status":item.inference_status,
                    "inference_latency_median_ms":item.inference_latency_median_ms,
                    "inference_latency_p95_ms":item.inference_latency_p95_ms,
                    "is_best":item.is_best,
                })
        else:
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
          "model_comparison":comparison.model_dump(mode="json") if comparison else {"status":"legacy_unavailable","message":"该实验创建于旧版本，此项评估数据不可用。"},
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
            value["classification"]={"metrics":{key:getattr(classification,key) for key in ("accuracy","precision","recall","f1","macro_precision","macro_recall","macro_f1","weighted_f1","roc_auc","pr_auc")},"confusion_matrix":classification.confusion_matrix.model_dump(mode="json"),"class_metrics":[item.model_dump(mode="json") for item in classification.class_metrics],"roc_status":classification.roc_status,"roc_unavailable_reason":classification.roc_unavailable_reason,"roc_curve":classification.roc_curve.model_dump(mode="json") if classification.roc_curve else None,"pr_status":classification.pr_status,"pr_unavailable_reason":classification.pr_unavailable_reason,"precision_recall_curve":classification.precision_recall_curve.model_dump(mode="json") if classification.precision_recall_curve else None}
        if artifact.regression:
            regression=artifact.regression
            value["regression"]={"metrics":{key:getattr(regression,key) for key in ("mae","mse","rmse","r2")},"points":[point.model_dump(mode="json") for point in regression.points],"sample_metadata":regression.sample_metadata.model_dump(mode="json")}
        if artifact.residual_summary:value["residual_summary"]=artifact.residual_summary.model_dump(mode="json")
        value["fold_stability"]=artifact.fold_stability.model_dump(mode="json") if artifact.fold_stability else None
        value["resources"]=artifact.resources.model_dump(mode="json") if artifact.resources else None
        value["learning_curve"]=artifact.learning_curve.model_dump(mode="json") if artifact.learning_curve else {"status":"legacy_unavailable"}
        value["permutation_importance"]=artifact.permutation_importance.model_dump(mode="json") if artifact.permutation_importance else {"status":"legacy_unavailable"}
        return value

    @classmethod
    def _sanitize(cls,value):
        if isinstance(value,dict): return {key:cls._sanitize(item) for key,item in value.items() if not _SENSITIVE_KEY.search(key) and not key.casefold().endswith("_path")}
        if isinstance(value,list): return [cls._sanitize(item) for item in value]
        if isinstance(value,Path): return "[local-path-redacted]"
        if isinstance(value,str):
            if len(value) <= 120 and not any(character.isspace() for character in value) and _SENSITIVE_KEY.search(value): return "[sensitive-field-redacted]"
            return _LOCAL_PATH.sub("[local-path-redacted]",value)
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
        basic,experiment=facts.get("basic",{}),facts.get("experiment",{}); leaderboard=facts.get("leaderboard",{}); comparison=facts.get("model_comparison",{}); evaluation=facts.get("best_model_evaluation",{}); risks=facts.get("risks_and_failures",{}); evidence=facts.get("evidence_completeness",{})
        summary_rows=f"<tr><th>Run ID</th><td>{esc(basic.get('run_id'))}</td></tr><tr><th>实验名称</th><td>{esc(basic.get('experiment_name'))}</td></tr><tr><th>任务类型</th><td>{esc(experiment.get('task_type'))}</td></tr><tr><th>数据集</th><td>{esc(experiment.get('dataset'))}</td></tr><tr><th>目标变量</th><td>{esc(experiment.get('target'))}</td></tr><tr><th>评价指标</th><td>{esc(experiment.get('metric'))}</td></tr><tr><th>验证策略</th><td>{esc(experiment.get('validation'))}</td></tr>"
        ranking_rows="".join(f"<tr><td>{esc(row.get('rank'))}</td><td>{esc(row.get('model_name'))}<small>{esc(row.get('model_id'))}</small></td><td>{esc(row.get('metric'))}</td><td class='number'>{cls._number(row.get('score'))}</td><td class='number'>{cls._number(row.get('fit_time_sec'))} s</td><td class='number'>{cls._latency(row)}</td><td>{'最佳模型' if row.get('is_best') else ''}</td></tr>" for row in leaderboard.get("rows",[])) or "<tr><td colspan='7'>模型排行榜记录不可用。</td></tr>"
        metric_source=evaluation.get("classification",{}).get("metrics") or evaluation.get("regression",{}).get("metrics") or evaluation.get("scalar_metrics",{})
        metric_rows="".join(f"<tr><th>{esc(key)}</th><td class='number'>{cls._number(value)}</td></tr>" for key,value in metric_source.items() if value is not None) or "<tr><td>详细评估指标记录不可用。</td></tr>"
        comparison_rows=comparison.get("rows",[]) if isinstance(comparison,dict) else []
        performance_metric_plot=cls._performance_metric_svg(comparison_rows,comparison.get("primary_metric"),comparison.get("metric_direction")) if comparison_rows else "<p>该实验创建于旧版本，此项评估数据不可用。</p>"
        performance_plot=cls._performance_time_svg(comparison_rows,comparison.get("primary_metric"),comparison.get("metric_direction")) if comparison_rows else "<p>该实验创建于旧版本，此项评估数据不可用。</p>"
        stability_rows="".join(f"<tr><th>{esc(row.get('display_name'))}</th><td>{esc('、'.join(cls._fold_number(score) for score in (row.get('fold_stability') or {}).get('scores',[])))}</td><td class='number'>{cls._fold_number((row.get('fold_stability') or {}).get('mean'))} ± {cls._fold_number((row.get('fold_stability') or {}).get('std'))}</td></tr>" for row in comparison_rows if row.get("status")=="completed") or "<tr><td colspan='3'>Fold 分数记录不可用。</td></tr>"
        learning=cls._learning_curve_svg(evaluation.get("learning_curve",{}))
        importance=cls._importance_html(evaluation.get("permutation_importance",{}))
        classification=evaluation.get("classification",{})
        confusion=cls._confusion_html(classification.get("confusion_matrix"))
        class_report=cls._class_metrics_html(classification.get("class_metrics"))
        roc_pr=cls._classification_curves_html(classification)
        if evaluation.get("regression"):
            plots=cls._regression_plots_html(evaluation.get("regression"))
            roc_pr=f"<style>section:has(.regression-plots)>h2{{display:none}}</style><div class='regression-plots' style='grid-column:1/-1'><h2>预测与残差</h2><div class='grid'>{plots}</div></div>"
        coverage=evaluation.get("prediction_coverage",{}); coverage_text=f"{esc(coverage.get('predicted_count'))} / {esc(coverage.get('original_count'))}" if coverage else "记录不可用"
        warning_items="".join(f"<li><strong>{esc(item.get('code'))}</strong>：{esc(item.get('message'))}</li>" for item in risks.get("warnings",[])) or "<li>未记录评估风险。</li>"
        failed_items="".join(f"<li><strong>{esc(item.get('model_name'))}</strong>：{esc(item.get('error'))}</li>" for item in risks.get("failed_models",[])) or "<li>没有记录失败模型。</li>"
        evidence_rows="".join(f"<tr><th>{esc(item.get('label'))}</th><td><span class='status {esc(item.get('status'))}'>{cls._status_label(item.get('status'))}</span></td></tr>" for item in evidence.get("items",[]))
        limitations="".join(f"<li>{esc(item)}</li>" for item in facts.get("limitations",[]))
        return f"""<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>AutoLab 实验报告</title><style>:root{{--ink:#10213b;--muted:#5f7186;--line:#dbe5ed;--soft:#f5f8fb;--accent:#0c8f98}}*{{box-sizing:border-box}}body{{margin:0;background:#eef3f7;color:var(--ink);font:15px/1.6 system-ui,'Microsoft YaHei',sans-serif}}main{{max-width:1040px;margin:32px auto;padding:0 20px 48px}}header,section{{margin-bottom:18px;padding:24px;border:1px solid var(--line);border-radius:14px;background:white}}h1{{margin:4px 0;font-size:30px}}h2{{margin:0 0 14px;font-size:21px}}p,ul{{margin-top:8px}}.eyebrow{{color:var(--accent);font-size:12px;font-weight:800}}.notice{{color:#76531f;background:#fff8e8;border-left:4px solid #d99a36;padding:12px 14px}}.table-wrap,.chart-scroll{{max-width:100%;overflow-x:auto}}table{{width:100%;border-collapse:collapse;min-width:560px}}th,td{{padding:10px 12px;border-bottom:1px solid #e5ebf0;text-align:left;vertical-align:top}}th{{color:var(--muted);font-weight:700}}td small{{display:block;color:var(--muted)}}.number{{font-variant-numeric:tabular-nums;text-align:right}}.status{{display:inline-block;padding:2px 8px;border-radius:999px;background:#edf2f7;font-size:12px;font-weight:800}}.status.recorded,.status.complete{{color:#087a67;background:#e5f7f1}}.grid{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}.validation-grid{{display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr);gap:28px;align-items:start}}svg{{display:block;width:100%;height:auto}}.axis{{stroke:#94a8b8;stroke-width:1}}.grid-line{{stroke:#e3eaf0;stroke-width:1}}.tick{{fill:#5f7186;font-size:13px}}.axis-title{{fill:#334155;font-size:14px;font-weight:700}}.point{{fill:#6f8fa7;stroke:white;stroke-width:2}}.point.best,.metric-column.best{{fill:var(--accent)}}.metric-column{{fill:#6f8fa7}}.metric-value,.metric-model{{fill:#304b60;font-size:13px;text-anchor:middle}}.metric-value{{font-weight:750}}.curve-train{{fill:none;stroke:#365f7a;stroke-width:2.5}}.curve-validation,.report-curve{{fill:none;stroke:var(--accent);stroke-width:2.5}}.importance{{display:grid;grid-template-columns:minmax(120px,.65fr) minmax(360px,3.35fr) 120px;gap:10px;align-items:center;margin:8px 0}}.bar{{height:8px;background:#e8eef3;border-radius:4px;overflow:hidden}}.bar i{{display:block;height:100%;background:var(--accent)}}.matrix{{width:auto;min-width:0}}.matrix td{{min-width:72px;text-align:center;font-variant-numeric:tabular-nums}}.class-report table{{min-width:0;table-layout:fixed}}@media(max-width:700px){{main{{margin:16px auto;padding:0 10px 30px}}header,section{{padding:18px}}.grid,.validation-grid{{grid-template-columns:1fr}}.importance{{grid-template-columns:90px minmax(160px,1fr) 90px}}h1{{font-size:25px}}}}</style></head><body><main><header><span class='eyebrow'>AUTOLAB · 结构化实验报告</span><h1>{esc(basic.get('experiment_name'))}</h1><p>Run {esc(basic.get('run_id'))} · Report {esc(basic.get('report_id'))} · 生成时间 {esc(basic.get('generated_at'))}</p><div class='notice'>本报告仅整理本次运行已保存的实验事实，不代表临床有效性、监管合规或目标设备验证通过。</div></header><section><h2>实验摘要</h2><div class='table-wrap'><table>{summary_rows}</table></div></section><section><h2>模型性能与资源</h2><p>训练耗时用于比较训练成本；推理 P50/P95 是完整模型流水线对单条样本执行 50 次后的延迟基准。</p><div class='table-wrap'><table><thead><tr><th>排名</th><th>模型</th><th>主指标</th><th class='number'>分数</th><th class='number'>训练耗时</th><th class='number'>单样本推理</th><th>结果</th></tr></thead><tbody>{ranking_rows}</tbody></table></div></section><section><h2>模型性能对比</h2>{performance_metric_plot}</section><section><h2>性能—训练耗时</h2>{performance_plot}</section><section><h2>Fold 稳定性</h2><div class='table-wrap'><table><thead><tr><th>模型</th><th>Fold Scores</th><th>Mean ± Std</th></tr></thead><tbody>{stability_rows}</tbody></table></div></section><div class='grid'><section><h2>最佳模型评估</h2><p><strong>{esc(evaluation.get('model_name'))}</strong> · 预测覆盖 {coverage_text}</p><table>{metric_rows}</table></section><section><h2>风险与失败模型</h2><h3>评估风险</h3><ul>{warning_items}</ul><h3>失败模型</h3><ul>{failed_items}</ul></section></div><section><h2>验证表现</h2><div class='validation-grid'><div><h3>混淆矩阵</h3>{confusion}</div><div class='class-report'><h3>分类报告</h3>{class_report}</div></div></section><section><h2>ROC / PR 曲线</h2><div class='grid'>{roc_pr}</div></section><section><h2>学习曲线</h2>{learning}</section><section><h2>排列特征重要性</h2>{importance}</section><section><h2>证据完整度</h2><div class='table-wrap'><table>{evidence_rows}</table></div></section><section><h2>限制说明</h2><ul>{limitations}</ul></section></main></body></html>"""

    @classmethod
    def _performance_metric_svg(cls,rows,metric,direction):
        values=[row for row in rows if row.get("status")=="completed" and isinstance(row.get("primary_score"),(int,float))]
        if not values:return "<p>主指标分数记录不可用。</p>"
        width=max(700,len(values)*120+96); height=340; left,right,top,bottom=68,28,50,54; pw=width-left-right; ph=height-top-bottom
        scores=[row["primary_score"] for row in values]; observed_min=min(scores); observed_max=max(scores)
        if observed_min>=0: low,high=0,(observed_max*1.12 if observed_max>0 else 1)
        else: low,high=min(observed_min*1.12,0),(max(observed_max*1.12,0) or 1)
        y=lambda value:top+(high-value)/(high-low)*ph
        zero_y=y(0); slot=pw/len(values); bar_width=min(80,max(48,slot*.56)); metric_label=html.escape(cls._metric_label(metric))
        ticks="".join(f"<line class='grid-line' x1='{left}' y1='{y(value):.2f}' x2='{left+pw}' y2='{y(value):.2f}'/><text class='tick' x='{left-10}' y='{y(value)+4:.2f}' text-anchor='end'>{value:.2f}</text>" for value in (high,(low+high)/2,low))
        columns=[]
        for index,row in enumerate(values):
            score=row["primary_score"]; center=left+slot*(index+.5); score_y=y(score); bar_y=min(zero_y,score_y); bar_height=max(2,abs(score_y-zero_y)); value_y=bar_y-9 if score>=0 else min(top+ph-5,bar_y+bar_height+18); name=html.escape(str(row.get("display_name") or row.get("model_id") or "记录不可用"))
            columns.append(f"<g><title>{name} · {metric_label} {cls._number(score)}</title><rect class='metric-column{' best' if row.get('is_best') else ''}' x='{center-bar_width/2:.2f}' y='{bar_y:.2f}' width='{bar_width:.2f}' height='{bar_height:.2f}' rx='5'/><text class='metric-value' x='{center:.2f}' y='{value_y:.2f}'>{cls._number(score)}</text><text class='metric-model' x='{center:.2f}' y='{top+ph+24}'>{name[:12]}</text></g>")
        direction_label="越高越好" if direction=="maximize" else "越低越好"
        chart=f"<svg style='min-width:{width}px' viewBox='0 0 {width} {height}' role='img' aria-label='各模型{metric_label}纵向柱形图'>{ticks}<line class='axis' x1='{left}' y1='{top}' x2='{left}' y2='{top+ph}'/><line class='axis' x1='{left}' y1='{zero_y:.2f}' x2='{left+pw}' y2='{zero_y:.2f}'/><text class='axis-title' x='16' y='{top+ph/2:.2f}' transform='rotate(-90 16 {top+ph/2:.2f})' text-anchor='middle'>{metric_label}</text>{''.join(columns)}</svg>"
        return f"<p>{metric_label} · {direction_label}</p><div class='chart-scroll'>{chart}</div>"

    @classmethod
    def _performance_time_svg(cls,rows,metric,direction):
        values=[row for row in rows if row.get("status")=="completed" and isinstance(row.get("primary_score"),(int,float)) and isinstance(row.get("fit_time_sec"),(int,float))]
        if not values:return "<p>分数或训练耗时记录不可用。</p>"
        times=[row["fit_time_sec"] for row in values]; scores=[row["primary_score"] for row in values]
        _,t1=cls._domain(times); t0=0; t1=max(t1,max(times),1e-9); s0,s1=cls._domain(scores); left,top,pw,ph=55,20,600,190
        x=lambda value:left+(value-t0)/(t1-t0)*pw
        y=lambda value:top+ph-(value-s0)/(s1-s0)*ph if direction=="maximize" else top+(value-s0)/(s1-s0)*ph
        colors=["#159184","#365f7a","#b06b34","#765c9e","#3f7f5f","#b04f68","#5977a8","#8a6f38"]
        points="".join(f"<g><circle class='point' style='fill:{colors[index%len(colors)]}' cx='{x(row['fit_time_sec']):.2f}' cy='{y(row['primary_score']):.2f}' r='7'><title>{html.escape(str(row.get('display_name')))} · {cls._number(row.get('primary_score'))} · {cls._number(row.get('fit_time_sec'))} s</title></circle><text class='tick' x='{x(row['fit_time_sec'])+9:.2f}' y='{y(row['primary_score'])-8:.2f}'>{cls._number(row.get('fit_time_sec'))} s</text></g>" for index,row in enumerate(values))
        legend="".join(f"<span class='chart-legend-item'><i style='background:{colors[index%len(colors)]}'></i>{html.escape(str(row.get('display_name') or row.get('model_id') or '记录不可用'))}</span>" for index,row in enumerate(values))
        chart=f"<svg viewBox='0 0 700 250' role='img' aria-label='性能与训练耗时散点图'><line class='axis' x1='{left}' y1='{top+ph}' x2='{left+pw}' y2='{top+ph}'/><line class='axis' x1='{left}' y1='{top}' x2='{left}' y2='{top+ph}'/>{points}<text x='350' y='242' text-anchor='middle'>训练耗时（秒）</text><text x='12' y='115' transform='rotate(-90 12 115)' text-anchor='middle'>{html.escape(str(metric))}</text></svg>"
        legend_style="<style>.chart-legend{display:flex;flex-wrap:wrap;justify-content:center;gap:8px 18px;margin-top:10px;color:#5f7186;font-size:13px}.chart-legend-item{display:inline-flex;align-items:center;gap:7px}.chart-legend-item i{display:inline-block;width:9px;height:9px;border-radius:50%}</style>"
        return f"{legend_style}{chart}<div class='chart-legend' aria-label='模型颜色图例'>{legend}</div>"

    @classmethod
    def _learning_curve_svg(cls,curve):
        if not isinstance(curve,dict) or curve.get("status")!="available" or len(curve.get("points",[]))<2:return "<p>该实验未记录可用的学习曲线。</p>"
        points=curve["points"]; scores=[value for point in points for value in (point["train_score"],point["validation_score"])]; metric=curve.get("metric"); low,high=cls._learning_domain(scores,metric); left,top,pw,ph=70,20,585,190
        x=lambda value:left+value*pw; y=lambda value:top+ph-(value-low)/(high-low)*ph
        path=lambda key:" ".join(("M" if index==0 else "L")+f"{x(point['train_fraction']):.2f},{y(point[key]):.2f}" for index,point in enumerate(points))
        ticks=[high-(high-low)*index/4 for index in range(5)]
        grid="".join(f"<line class='grid-line' x1='{left}' y1='{y(value):.2f}' x2='{left+pw}' y2='{y(value):.2f}'/><text class='tick' x='{left-9}' y='{y(value)+4:.2f}' text-anchor='end'>{value:.3f}</text>" for value in ticks)
        x_ticks="".join(f"<text class='tick' x='{x(point['train_fraction']):.2f}' y='{top+ph+18}' text-anchor='middle'>{round(point['train_fraction']*100)}%</text>" for point in points)
        metric_label=html.escape(cls._metric_label(metric)); elapsed=curve.get("diagnostic_time_sec")
        elapsed_label=f"{elapsed:.2f} 秒" if isinstance(elapsed,(int,float)) else "记录不可用"
        meta=f"<p><strong>指标：{metric_label}</strong><br><small>诊断耗时：{elapsed_label}</small></p>"
        chart=f"<svg viewBox='0 0 700 270' role='img' aria-label='{metric_label} Train Score 和 Validation Score 学习曲线'>{grid}<line class='axis' x1='{left}' y1='{top+ph}' x2='{left+pw}' y2='{top+ph}'/><line class='axis' x1='{left}' y1='{top}' x2='{left}' y2='{top+ph}'/><path class='curve-train' d='{path('train_score')}'/><path class='curve-validation' d='{path('validation_score')}'/>{x_ticks}<text x='350' y='252' text-anchor='middle'>训练数据比例</text><text x='16' y='115' transform='rotate(-90 16 115)' text-anchor='middle'>{metric_label}</text><text x='70' y='266'>Train Score（蓝） / Validation Score（绿）</text></svg>"
        return meta+chart

    @classmethod
    def _learning_domain(cls,values,metric):
        low,high=min(values),max(values); observed=high-low
        if metric in {"accuracy","precision","recall","f1","macro_precision","macro_recall","macro_f1","micro_f1","weighted_f1","roc_auc","pr_auc"}:
            target=max(observed*1.2,.1); midpoint=(low+high)/2; low=max(0,midpoint-target/2); high=min(1,midpoint+target/2)
            if high-low<target:
                if low==0:high=min(1,target)
                elif high==1:low=max(0,1-target)
            return low,high
        return cls._domain(values)

    @staticmethod
    def _metric_label(value):
        return {"accuracy":"准确率","precision":"精确率","recall":"召回率","f1":"F1","macro_precision":"宏平均精确率","macro_recall":"宏平均召回率","macro_f1":"宏平均 F1","micro_f1":"微平均 F1","weighted_f1":"加权 F1","roc_auc":"ROC-AUC","pr_auc":"PR-AUC","mae":"平均绝对误差","mse":"均方误差","rmse":"均方根误差","r2":"决定系数 R²"}.get(value,str(value or "未知指标"))

    @classmethod
    def _importance_html(cls,artifact):
        if not isinstance(artifact,dict) or artifact.get("status")!="available":return "<p>该实验未记录可用的排列特征重要性。</p>"
        items=artifact.get("items",[])[:15]; maximum=max([abs(item.get("importance_mean",0)) for item in items] or [1]) or 1
        rows="".join(f"<div class='importance'><strong>{html.escape(str(item.get('feature_name')))}</strong><span class='bar'><i style='width:{max(2,abs(item.get('importance_mean',0))/maximum*100):.2f}%'></i></span><span class='number'>{cls._number(item.get('importance_mean'))}</span></div>" for item in items)
        note="排列特征重要性表示打乱该字段后模型性能的变化，不代表因果关系；高度相关字段可能分摊重要性。"
        return rows+f"<p>{html.escape(note)}</p>"

    @classmethod
    def _confusion_html(cls, artifact):
        if not isinstance(artifact, dict) or not artifact.get("labels") or not artifact.get("matrix"):
            return "<p>混淆矩阵记录不可用。</p>"
        labels=artifact["labels"]; matrix=artifact["matrix"]; normalized=artifact.get("normalized_matrix") or []
        head="".join(f"<th>预测：{html.escape(str(label))}</th>" for label in labels)
        rows=[]
        for row_index,label in enumerate(labels):
            cells=[]
            for column_index,count in enumerate(matrix[row_index]):
                ratio=normalized[row_index][column_index] if row_index<len(normalized) and column_index<len(normalized[row_index]) else None
                ratio_text=f"<small>行占比 {ratio:.1%}</small>" if isinstance(ratio,(int,float)) else ""
                cells.append(f"<td>{html.escape(str(count))}{ratio_text}</td>")
            rows.append(f"<tr><th>实际：{html.escape(str(label))}</th>{''.join(cells)}</tr>")
        return f"<div class='table-wrap'><table class='matrix'><thead><tr><th></th>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table></div>"

    @classmethod
    def _class_metrics_html(cls, metrics):
        if not isinstance(metrics,list) or not metrics:return "<p>分类报告记录不可用。</p>"
        rows="".join(f"<tr><th>{html.escape(str(item.get('label')))}</th><td class='number'>{cls._number(item.get('precision'))}</td><td class='number'>{cls._number(item.get('recall'))}</td><td class='number'>{cls._number(item.get('f1'))}</td><td class='number'>{html.escape(str(item.get('support','记录不可用')))}</td></tr>" for item in metrics)
        return f"<div class='table-wrap'><table><thead><tr><th>类别</th><th>Precision</th><th>Recall</th><th>F1</th><th>Support</th></tr></thead><tbody>{rows}</tbody></table></div>"

    @classmethod
    def _classification_curves_html(cls, classification):
        if not isinstance(classification,dict): return "<p>分类曲线记录不可用。</p>"
        return cls._curve_svg(classification.get("roc_curve"),"ROC",classification.get("roc_status"),classification.get("roc_unavailable_reason"))+cls._curve_svg(classification.get("precision_recall_curve"),"PR",classification.get("pr_status"),classification.get("pr_unavailable_reason"))

    @classmethod
    def _regression_plots_html(cls, regression):
        points=regression.get("points",[]) if isinstance(regression,dict) else []
        if not points:return "<p>该实验未记录可用的预测与残差绘图点。</p>"
        def scatter(title,x_key,y_key,x_label,y_label,reference):
            xs=[float(point[x_key]) for point in points]; ys=[float(point[y_key]) for point in points]
            x0,x1=cls._domain(xs); y0,y1=cls._domain(ys); left,top,pw,ph=52,20,300,210
            x=lambda value:left+(value-x0)/(x1-x0)*pw; y=lambda value:top+ph-(value-y0)/(y1-y0)*ph
            reference_svg=""
            if reference=="diagonal":
                low=max(x0,y0); high=min(x1,y1)
                if low<=high:reference_svg=f"<line class='grid-line' x1='{x(low):.2f}' y1='{y(low):.2f}' x2='{x(high):.2f}' y2='{y(high):.2f}'/>"
            elif reference=="zero" and y0<=0<=y1:
                reference_svg=f"<line class='grid-line' x1='{left}' y1='{y(0):.2f}' x2='{left+pw}' y2='{y(0):.2f}'/>"
            dots="".join(f"<circle class='point' cx='{x(value_x):.2f}' cy='{y(value_y):.2f}' r='3'/>" for value_x,value_y in zip(xs,ys))
            return f"<div><h3>{title}</h3><svg viewBox='0 0 380 270' role='img' aria-label='{title}'><line class='axis' x1='{left}' y1='{top+ph}' x2='{left+pw}' y2='{top+ph}'/><line class='axis' x1='{left}' y1='{top}' x2='{left}' y2='{top+ph}'/>{reference_svg}{dots}<text x='200' y='260' text-anchor='middle'>{x_label}</text><text x='12' y='125' transform='rotate(-90 12 125)' text-anchor='middle'>{y_label}</text></svg></div>"
        return scatter("Prediction vs Truth","true_value","predicted_value","真实值","预测值","diagonal")+scatter("Residual Plot","predicted_value","residual","预测值","残差","zero")

    @classmethod
    def _curve_svg(cls,curve,title,status,reason):
        if status!="available" or not isinstance(curve,dict) or not curve.get("x") or not curve.get("y"):
            labels={"not_applicable":"不适用","not_generated":"未生成","generation_failed":"生成失败"}
            return f"<div><h3>{html.escape(title)} 曲线</h3><p>{labels.get(status,'记录不可用')}：{html.escape(str(reason or '未记录原因'))}</p></div>"
        xs,ys=curve["x"],curve["y"]; left,top,pw,ph=45,20,300,210
        path=" ".join(("M" if index==0 else "L")+f"{left+float(x)*pw:.2f},{top+ph-float(y)*ph:.2f}" for index,(x,y) in enumerate(zip(xs,ys)))
        auc=curve.get("auc"); auc_text=cls._number(auc)
        x_label="假正例率" if title=="ROC" else "召回率"; y_label="真正例率" if title=="ROC" else "精确率"
        return f"<div><h3>{html.escape(title)} 曲线 · AUC {auc_text}</h3><svg viewBox='0 0 380 270' role='img' aria-label='{html.escape(title)} 曲线'><line class='axis' x1='{left}' y1='{top+ph}' x2='{left+pw}' y2='{top+ph}'/><line class='axis' x1='{left}' y1='{top}' x2='{left}' y2='{top+ph}'/><path class='report-curve' d='{path}'/><text x='195' y='260' text-anchor='middle'>{x_label}</text><text x='12' y='125' transform='rotate(-90 12 125)' text-anchor='middle'>{y_label}</text></svg></div>"

    @classmethod
    def _latency(cls,row):
        if row.get("inference_status")!="available": return "不可用"
        median=row.get("inference_latency_median_ms"); p95=row.get("inference_latency_p95_ms")
        if not isinstance(median,(int,float)) or not isinstance(p95,(int,float)): return "不可用"
        return f"P50 {median:.3f} / P95 {p95:.3f} ms"

    @staticmethod
    def _domain(values):
        low,high=min(values),max(values); span=high-low or max(abs(high)*.1,1)
        return low-span*.08,high+span*.08

    @staticmethod
    def _number(value):
        return "记录不可用" if not isinstance(value,(int,float)) else f"{value:.4f}"

    @staticmethod
    def _fold_number(value):
        return "记录不可用" if not isinstance(value,(int,float)) else f"{value:.2f}"

    @staticmethod
    def _status_label(value):
        return {"recorded":"已记录","complete":"完整","partial":"部分缺失","unavailable":"记录不可用","evidence_insufficient":"证据不足"}.get(value,"记录不可用")

default_report_service=AlgorithmReportService()
