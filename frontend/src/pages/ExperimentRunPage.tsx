import { BarChart3, Clock3, RefreshCcw } from "lucide-react";
import { useEffect, useState } from "react";
import type { PageKey } from "../app/App";
import { getExperimentDesignSnapshot, getRunResult, getRunStatus } from "../api/client";
import { StepPills } from "../components/StepPills";
import { FeedbackState } from "../components/feedback/FeedbackState";
import { modelLabel, runStageLabel, runStatusLabel, validationLabel } from "../components/presentation/displayLabels";
import { buildExecutionPlan, buildRunProvenance } from "../components/run/runProvenance";
import { AgentRunWorkspace } from "../components/run/AgentRunWorkspace";
import { useWorkflow } from "../stores/useWorkflow";
import { workflowStore } from "../stores/workflowStore";
import type { ExperimentDesignSnapshot } from "../types/p0";

type Props = { navigate: (page: PageKey) => void; historicalRunId?: string | null };

export function ExperimentRunPage({ navigate, historicalRunId = null }: Props) {
  const { result, runStatus: storedRunStatus, setupSession } = useWorkflow();
  const [historicalSnapshot, setHistoricalSnapshot] = useState<ExperimentDesignSnapshot | null>(null);
  const [historicalLoading, setHistoricalLoading] = useState(Boolean(historicalRunId));
  const [polling, setPolling] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const runStatus = historicalRunId && storedRunStatus?.run_id !== historicalRunId ? null : storedRunStatus;

  useEffect(() => {
    if (!historicalRunId) {
      setHistoricalSnapshot(null);
      setHistoricalLoading(false);
      return;
    }
    let active = true;
    setHistoricalLoading(true);
    Promise.allSettled([getRunStatus(historicalRunId), getExperimentDesignSnapshot(historicalRunId)])
      .then(([statusResult, snapshotResult]) => {
        if (!active) return;
        if (statusResult.status === "fulfilled") workflowStore.setRunStatus(statusResult.value);
        else setError("无法恢复该历史实验的运行状态，请返回实验中心重试。");
        if (snapshotResult.status === "fulfilled") setHistoricalSnapshot(snapshotResult.value);
      })
      .finally(() => { if (active) setHistoricalLoading(false); });
    return () => { active = false; };
  }, [historicalRunId]);


  async function refreshNow() {
    if (!runStatus?.run_id || polling) return;
    setPolling(true); setError(null);
    try { workflowStore.setRunStatus(await getRunStatus(runStatus.run_id)); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "运行状态查询失败，请稍后重试。"); }
    finally { setPolling(false); }
  }

  useEffect(() => {
    if (!runStatus || runStatus.status === "completed" || runStatus.status === "failed") return;
    const started = Date.now();
    const timer = window.setInterval(() => setElapsed(Math.floor((Date.now() - started) / 1000)), 1000);
    return () => window.clearInterval(timer);
  }, [runStatus?.run_id, runStatus?.status]);

  useEffect(() => {
    if (!runStatus?.run_id || runStatus.status === "completed" || runStatus.status === "failed") return;
    let active = true;
    const refresh = async () => {
      setPolling(true);
      try { const value = await getRunStatus(runStatus.run_id!); if (active) workflowStore.setRunStatus(value); }
      catch (reason) { if (active) setError(reason instanceof Error ? reason.message : "运行状态查询失败"); }
      finally { if (active) setPolling(false); }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 2000);
    return () => { active = false; window.clearInterval(timer); };
  }, [runStatus?.run_id, runStatus?.status]);

  useEffect(() => {
    if (!runStatus?.run_id || runStatus.status !== "completed" || result) return;
    void getRunResult(runStatus.run_id).then((value) => {
      workflowStore.setRunStatus({ ...runStatus, current_model: value.best_model, completed_models: value.ranking.map((item) => item.model_id), failed_models: value.failed_models.map((item) => item.model_id), log_lines: value.logs });
      workflowStore.setResult(value);
    }).catch((reason) => setError(reason instanceof Error ? reason.message : "实验结果加载失败"));
  }, [result, runStatus]);

  if (historicalLoading) return <section className="studio-page core-console-page"><StepPills current="run" navigate={navigate} historicalRunId={historicalRunId}/><div className="studio-panel loading-state"><RefreshCcw size={18}/><strong>正在恢复真实运行界面…</strong></div></section>;

  const historicalAgentSessionId = historicalSnapshot?.execution_mode === "agent_optimization" ? historicalSnapshot.agent_session?.session_id : null;
  if (historicalAgentSessionId) return <AgentRunWorkspace navigate={navigate} sessionId={historicalAgentSessionId} historicalRunId={historicalRunId} readOnly/>;
  if (!historicalRunId && setupSession?.executionMode === "agent_optimization") return <AgentRunWorkspace navigate={navigate}/>;

  if (!runStatus) return <section className="studio-page core-console-page"><StepPills current="run" navigate={navigate}/><header className="studio-page-header"><span className="studio-kicker">实验运行</span><h1>还没有启动实验</h1><p>请先在详细方案中确认实验设计。</p></header><button className="primary-button" type="button" onClick={() => navigate("plan")}>返回详细方案</button></section>;

  const completed = runStatus.status === "completed";
  const failed = runStatus.status === "failed";
  const provenance = buildRunProvenance(setupSession?.confirmedPlan ?? null, runStatus);
  const plan = buildExecutionPlan(setupSession?.confirmedPlan ?? null);
  const logs = runStatus.log_lines.length ? runStatus.log_lines : ["等待后端返回运行记录。"];
  const validationAdjustment = runStatus.compile_feedback?.validation_adjustments.find((item) => item.field === "validation.strategy");
  const actualValidation = validationAdjustment ? validationLabel(validationAdjustment.compiled_value) : provenance.validation;
  const actualModels = runStatus.compile_feedback?.executed_models.map((item) => item.display_name || modelLabel(item.id)) ?? provenance.models;
  const validationReport = result?.metrics._validation as { strategy?: string; fold_count?: number; warnings?: string[] } | undefined;

  return <section className="studio-page core-console-page">
    <StepPills current="run" navigate={navigate} historicalRunId={runStatus.run_id}/>
    <header className="studio-page-header"><span className="studio-kicker">实验运行</span><h1>{completed ? "实验已完成" : failed ? "实验运行失败" : "实验正在执行"}</h1><p>AutoLab 当前采用同步执行；页面只展示后端返回的真实阶段，不模拟 Trial、Fold 或百分比。</p></header>
    {error ? <FeedbackState tone="danger" title="运行状态暂时无法更新" description={error} action={runStatus.run_id && !completed && !failed ? <button className="secondary-button" type="button" disabled={polling} onClick={() => void refreshNow()}>重新查询</button> : null} /> : null}

    <section className={`studio-panel run-hero-panel ${failed ? "danger" : completed ? "success" : ""}`}>
      <div><span className="studio-kicker">{runStatusLabel(runStatus.status)}</span><h2>{completed ? "训练与结果生成均已完成" : failed ? "实验执行未完成" : "实验仍在运行，请等待状态更新"}</h2><p>运行编号：{runStatus.run_id ?? "正在创建"}</p></div>
      <div className="run-live-facts"><Clock3 size={18}/><strong>{completed || failed ? "已结束" : `已等待 ${elapsed} 秒`}</strong>{polling ? <span className="inline-status"><RefreshCcw size={14}/> 正在同步</span> : null}</div>
    </section>

    {provenance.planId ? <section className="studio-panel run-source-card"><div className="studio-section-heading"><div><span className="studio-kicker">实验来源</span><h2>已确认实验方案</h2></div><span className="studio-status-pill">第 {provenance.revision} 版</span></div><div className="run-source-grid"><Metric label="实验控制方式" value={provenance.controlMode}/><Metric label="目标变量" value={provenance.target}/><Metric label="评价指标" value={provenance.metric}/><Metric label="验证策略" value={provenance.validation}/><Metric label="模型范围" value={provenance.models.join("、") || "未保存"}/></div><p className="studio-note">方案编号：{provenance.planId}</p></section> : <section className="studio-panel"><h2>实验来源</h2><p className="studio-note">该历史运行没有保存已确认方案。</p></section>}

    {plan.available ? <section className="studio-panel run-execution-card"><div className="studio-section-heading"><div><span className="studio-kicker">执行计划</span><h2>方案值与真实执行范围</h2></div></div><div className="run-source-grid"><Metric label="方案验证方式" value={plan.validation}/><Metric label="实际验证方式" value={actualValidation}/><Metric label="实际模型范围" value={actualModels.join("、")}/><Metric label="交叉验证折数" value={validationReport?.fold_count ?? plan.folds ?? "由验证策略确定"}/><Metric label="搜索预算" value={plan.searchBudget}/><Metric label="资源限制" value={plan.resourceLimit}/></div>{validationReport?.strategy === "leave_one_group_out" ? <><p className="studio-note">每个 Group 依次作为验证集，共执行 {validationReport.fold_count} 个 Fold。</p>{validationReport.warnings?.map((warning) => <div className="studio-alert warning" key={warning}>{warning}</div>)}</> : null}</section> : null}

    <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">实际执行反馈</span><h2>模型与执行前检查状态</h2></div></div><div className="studio-metric-strip"><Metric label="当前阶段" value={runStageLabel(runStatus.current_stage || runStatus.status)}/><Metric label="当前模型" value={runStatus.current_model ? modelLabel(runStatus.current_model) : "暂未提供中间模型"}/><Metric label="已完成模型" value={runStatus.completed_models.length}/><Metric label="失败模型" value={runStatus.failed_models.length}/></div>
      {runStatus.compile_feedback?.filtered_models.length ? <div className="studio-alert warning">有 {runStatus.compile_feedback.filtered_models.length} 个模型在编译阶段被过滤；详细原因将在结果页“运行审计”中展示。</div> : null}
    </section>

    <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">真实运行记录</span><h2>运行日志</h2></div></div><pre className="log-block">{logs.join("\n")}</pre></section>
    {failed ? <div className="studio-alert danger">{logs[logs.length - 1] || "实验运行失败，请检查后端日志。"}</div> : null}
    {completed ? <div className="studio-actions"><button className="primary-button large" type="button" onClick={() => navigate("results")}><BarChart3 size={18}/>查看实验结果</button></div> : null}
  </section>;
}

function Metric({ label, value }: { label: string; value: string | number }) { return <div className="studio-metric"><span>{label}</span><strong>{value}</strong></div>; }
