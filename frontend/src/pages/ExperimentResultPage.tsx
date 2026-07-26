import { AlertTriangle, CheckCircle2, FileText, RefreshCcw, Trophy } from "lucide-react";
import { useEffect, useState } from "react";

import type { PageKey } from "../app/App";
import { createAlgorithmReport, createDeploymentCodePreview, createDeploymentValidation, createModelExport, downloadModelPackage, generateExperimentIntelligence, getAgentSession, getDeploymentCodePreviews, getDeploymentValidation, getModelPackageManifest, getOptimizationInsights, getReproducibilityManifest, getRunAlgorithmReports, getRunModelExports, getRunResult, getRunSummary } from "../api/client";
import { StepPills } from "../components/StepPills";
import { FeedbackState } from "../components/feedback/FeedbackState";
import { metricLabel, modelLabel, searchBudgetLabel, validationLabel } from "../components/presentation/displayLabels";
import { describeTechnicalMessage } from "../components/presentation/userFacingError";
import { AgentRunContextCard } from "../components/results/AgentRunContextCard";
import { EvaluationOverview } from "../components/results/EvaluationOverview";
import { ExperimentSourceCard } from "../components/results/ExperimentSourceCard";
import { ModelEvaluationPanel } from "../components/results/ModelEvaluationPanel";
import { OptimizationAdvisorCard } from "../components/results/OptimizationAdvisorCard";
import { parameterRows } from "../components/results/parameterPresentation";
import { availableResultTabs, initialResultTab, type ResultTab } from "../components/results/resultNavigation";
import { useWorkflow } from "../stores/useWorkflow";
import { workflowStore } from "../stores/workflowStore";
import type { AgentSessionDetail, AlgorithmReportManifest, AnalysisReport, CompileFeedback, DeploymentCodePreview, DeploymentValidationArtifact, ExperimentIntelligenceReport, ExperimentRunResult, ModelExportRecord, ModelPackageManifest, OptimizationInsight, ReproducibilityManifest, ResultPresentationContext } from "../types/p0";

type Props = {
  navigate: (page: PageKey) => void;
  initialTab?: ResultTab;
  restoring?: boolean;
  restoreError?: string | null;
  onTabChange?: (tab: ResultTab) => void;
};

const missingLabel = "历史实验未保存该信息";

export function ExperimentResultPage({
  navigate,
  initialTab = "实验结论",
  restoring = false,
  restoreError = null,
  onTabChange
}: Props) {
  const {
    runStatus, result, summary, experimentSource,
    evaluationArtifactsByModel, evaluationArtifactLoadingByModel, evaluationArtifactErrorByModel
  } = useWorkflow();
  const [activeTab, setActiveTab] = useState<ResultTab>(initialTab);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [insights, setInsights] = useState<OptimizationInsight[]>([]);
  const [insightError, setInsightError] = useState<string | null>(null);
  const [agentContext, setAgentContext] = useState<AgentSessionDetail | null>(null);
  const [modelExport, setModelExport] = useState<ModelExportRecord | null>(null);
  const [deploymentValidation, setDeploymentValidation] = useState<DeploymentValidationArtifact | null>(null);
  const [deliveryBusy, setDeliveryBusy] = useState(false);
  const [intelligence, setIntelligence] = useState<ExperimentIntelligenceReport | null>(null);
  const [report, setReport] = useState<AlgorithmReportManifest | null>(null);
  const [codePreview, setCodePreview] = useState<DeploymentCodePreview | null>(null);
  const [packageManifest, setPackageManifest] = useState<ModelPackageManifest | null>(null);
  const [reproducibility, setReproducibility] = useState<ReproducibilityManifest | null>(null);

  useEffect(() => {
    if (!runStatus?.run_id || runStatus.status !== "completed") return;
    setLoading(true); setError(null);
    void getRunSummary(runStatus.run_id)
      .then(workflowStore.setSummary)
      .catch(async () => {
        try {
          workflowStore.setResult(await getRunResult(runStatus.run_id!));
          setError("实验摘要暂时无法加载，已安全降级为基础结果视图。");
        } catch (reason) {
          setError(reason instanceof Error ? reason.message : "实验结果加载失败");
        }
      })
      .finally(() => setLoading(false));
  }, [runStatus?.run_id, runStatus?.status]);

  useEffect(() => { if (runStatus?.run_id && runStatus.status === "completed") void generateExperimentIntelligence(runStatus.run_id).then(setIntelligence).catch(() => setIntelligence(null)); }, [runStatus?.run_id, runStatus?.status]);

  useEffect(() => {
    if (!runStatus?.run_id || runStatus.status !== "completed") return;
    setInsightError(null);
    void getOptimizationInsights(runStatus.run_id).then(setInsights)
      .catch((reason) => setInsightError(reason instanceof Error ? reason.message : "优化建议加载失败"));
  }, [runStatus?.run_id, runStatus?.status]);

  useEffect(() => {
    const sessionId = localStorage.getItem("autolab.agent.session_id");
    if (!sessionId || !runStatus?.run_id) return;
    void getAgentSession(sessionId).then((value) => {
      setAgentContext(value.rounds.some((round) => round.run_id === runStatus.run_id) ? value : null);
    }).catch(() => setAgentContext(null));
  }, [runStatus?.run_id]);

  useEffect(() => {
    if (!runStatus?.run_id) return;
    const runId = runStatus.run_id;
    void getReproducibilityManifest(runId).then(setReproducibility).catch(() => setReproducibility(null));
    void getRunAlgorithmReports(runId).then((items) => setReport(items[0] ?? null)).catch(() => setReport(null));
    void getRunModelExports(runId).then(async (items) => {
      const item = items[0] ?? null;
      setModelExport(item);
      if (!item) return;
      void getModelPackageManifest(item.export_id).then(setPackageManifest).catch(() => setPackageManifest(null));
      void getDeploymentCodePreviews(item.export_id).then((values) => setCodePreview(values[0] ?? null)).catch(() => setCodePreview(null));
      if (item.status === "created") void getDeploymentValidation(item.export_id).then(setDeploymentValidation).catch(() => setDeploymentValidation(null));
    }).catch(() => setModelExport(null));
  }, [runStatus?.run_id]);

  const presentation = summary?.run.presentation ?? undefined;
  const metric = presentation?.metric ?? result?.ranking[0]?.metric ?? missingLabel;
  const runFailed = runStatus?.status === "failed";
  const visibleTabs = availableResultTabs(Boolean(result), Boolean(runFailed));

  useEffect(() => {
    setActiveTab(initialTab);
  }, [initialTab, runStatus?.run_id]);

  useEffect(() => {
    if (!result && runFailed) setActiveTab(initialResultTab(false, true));
  }, [result, runFailed]);

  if (restoreError) {
    return <section className="studio-page">
      <FeedbackState
        tone="danger"
        title="实验结果加载失败"
        description={restoreError}
        action={<button className="secondary-button" type="button" onClick={() => navigate("history")}>返回实验中心</button>}
      />
    </section>;
  }
  if (restoring && !runStatus) {
    return <section className="studio-page"><section className="studio-panel loading-state"><RefreshCcw size={18}/><strong>正在恢复实验结果…</strong></section></section>;
  }
  if (!runStatus) return <EmptyState navigate={navigate} />;

  return <section className="studio-page">
    <StepPills current="results" navigate={navigate} />
    <nav className="experiment-breadcrumb" aria-label="面包屑"><button type="button" onClick={() => navigate("history")}>实验中心</button><span>/</span><span>{presentation?.experiment_name ?? result?.experiment_id ?? "当前实验"}</span><span>/</span><strong>实验结果</strong></nav>
    <header className="studio-page-header">
      <span className="studio-kicker">实验结果</span>
      <h1>{presentation?.experiment_name ?? result?.experiment_id ?? "实验结果"}</h1>
      <p>结论、评估、设计依据和运行审计均来自后端保存的实验事实。</p>
    </header>
    {error ? <div className="studio-alert danger">{error}</div> : null}
    {loading && !result ? <section className="studio-panel loading-state"><RefreshCcw size={18}/><strong>正在加载实验结果…</strong></section> : null}

    {!result && runFailed ? <FeedbackState tone="danger" title="实验执行失败" description="实验没有生成可评估结果，运行审计仍保留后端返回的失败阶段和运行记录。" action={<button className="secondary-button" type="button" onClick={() => navigate("run")}>返回运行页</button>} /> : null}

    {result || runFailed ? <>
      <div className="studio-tabs" role="tablist" aria-label="实验结果内容">
        {visibleTabs.map((tab) => <button key={tab} className={activeTab === tab ? "active" : ""} type="button" onClick={() => { setActiveTab(tab); onTabChange?.(tab); }}>{tab}</button>)}
      </div>
      {result && activeTab === "实验结论" ? <ConclusionTab analysis={summary?.analysis ?? null} result={result} metric={metric} modelNames={summary?.model_display_names ?? {}} insights={insights} insightError={insightError} intelligence={intelligence} presentation={presentation} agentContext={agentContext}/> : null}
      {activeTab === "模型评估" ? result ? <EvaluationTab runId={runStatus.run_id!} result={result} summary={summary} metric={metric}/> : <NoEvaluation/> : null}
      {result && activeTab === "实验交付" ? <DeliveryTab result={result} runId={runStatus.run_id!} report={report} modelExport={modelExport} packageManifest={packageManifest} deployment={deploymentValidation} codePreview={codePreview} busy={deliveryBusy} onReport={async (format) => { setDeliveryBusy(true); setError(null); try { setReport(await createAlgorithmReport(runStatus.run_id!, format)); } catch (reason) { setError(messageOf(reason, "实验报告生成失败")); } finally { setDeliveryBusy(false); } }} onExport={async () => { if (!result.best_model) return; setDeliveryBusy(true); setError(null); try { const value = await createModelExport(runStatus.run_id!, result.best_model); setModelExport(value); setPackageManifest(await getModelPackageManifest(value.export_id)); } catch (reason) { setError(messageOf(reason, "模型交付包创建失败")); } finally { setDeliveryBusy(false); } }} onDownload={async () => { if (!modelExport) return; setDeliveryBusy(true); setError(null); try { await downloadModelPackage(runStatus.run_id!, modelExport.export_id, modelExport.file_name); } catch (reason) { setError(messageOf(reason, "模型交付包下载失败，请重试")); } finally { setDeliveryBusy(false); } }} onValidate={async () => { if (!modelExport) return; setDeliveryBusy(true); setError(null); try { setDeploymentValidation(await createDeploymentValidation(modelExport.export_id)); } catch (reason) { setError(messageOf(reason, "部署验证失败")); } finally { setDeliveryBusy(false); } }} onPreview={async () => { if (!modelExport) return; setDeliveryBusy(true); setError(null); try { setCodePreview(await createDeploymentCodePreview(modelExport.export_id, "both")); } catch (reason) { setError(messageOf(reason, "部署代码 Preview 生成失败")); } finally { setDeliveryBusy(false); } }}/> : null}
      {activeTab === "复现与审计" ? <AuditTab result={result} compileFeedback={runStatus.compile_feedback ?? null} agentContext={agentContext} runId={runStatus.run_id ?? "未生成"} fallbackLogs={runStatus.log_lines} failedModelIds={runStatus.failed_models} modelNames={summary?.model_display_names ?? {}} navigate={navigate} source={experimentSource} presentation={presentation} reproducibility={reproducibility}/> : null}
    </> : !loading ? <EmptyState navigate={navigate}/> : null}
  </section>;
}

function ConclusionTab({ analysis, result, metric, modelNames, insights, insightError, intelligence, presentation, agentContext }: {
  analysis: AnalysisReport | null; result: ExperimentRunResult; metric: string;
  modelNames: Record<string, string>; insights: OptimizationInsight[]; insightError: string | null; intelligence: ExperimentIntelligenceReport | null;
  presentation: ResultPresentationContext | undefined; agentContext: AgentSessionDetail | null;
}) {
  const best = result.ranking.find((row) => row.model_id === result.best_model) ?? result.ranking[0] ?? null;
  const warnings = analysis?.warnings ?? [];
  return <div className="result-tab-stack">
    <section className="studio-panel result-conclusion-card">
      <div className="studio-section-heading"><div><span className="studio-kicker">算法分析结果 · 规则分析</span><h2>实验结论</h2></div><Trophy size={22}/></div>
      <div className="studio-metric-strip">
        <Metric label="推荐模型" value={best ? modelLabel(best.model_id, modelNames) : "暂无可用模型"}/>
        <Metric label="核心指标" value={metricLabel(metric)}/>
        <Metric label="最佳分数" value={formatScore(best?.score)}/>
        <Metric label="目标状态" value={analysis ? recommendationLabel(analysis.recommendation) : "未设置量化实验目标"}/>
      </div>
      {agentContext?.session.stop_resolution ? <p className="studio-note"><strong>停止原因：</strong>{agentContext.session.stop_resolution.primary_reason}</p> : null}
      <p className="studio-note">{analysis?.summary ?? "该历史实验没有保存分析报告，模型排行仍可正常查看。"}</p>
      {analysis?.reasons.length ? <section className="insight-section"><h3>主要依据</h3><ul className="insight-list">{analysis.reasons.slice(0, 3).map((item) => <li key={item.code}><CheckCircle2 size={16}/><span>{item.message}</span></li>)}</ul></section> : null}
      <section className="insight-section"><h3>主要风险</h3>{warnings.length ? <ul className="insight-list warning-list">{warnings.slice(0, 3).map((item) => <li key={item.code}><AlertTriangle size={16}/><span>{item.message}</span></li>)}</ul> : <p className="insight-empty">当前分析未识别到需要优先处理的风险。</p>}</section>
    </section>
    <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">本次结果的比较口径</span><h2>简版实验口径</h2></div></div><div className="studio-metric-strip">
      <Metric label="Dataset" value={presentation?.dataset_name ?? presentation?.dataset_id ?? missingLabel}/>
      <Metric label="Target" value={presentation?.target ?? missingLabel}/>
      <Metric label="Group" value={presentation?.group ?? "未设置"}/>
      <Metric label="Metric" value={metricLabel(presentation?.metric)}/>
      <Metric label="Validation" value={validationLabel(presentation?.validation)}/>
      <Metric label="实际模型范围" value={result.ranking.map((item) => modelLabel(item.model_id, modelNames)).join("、") || "无成功模型"}/>
      <Metric label="Trial / Round" value={agentContext ? `${agentContext.session.budget_consumption.trials_used} Trial / ${agentContext.session.budget_consumption.rounds_used} Round` : searchBudgetLabel(presentation?.search_budget)}/>
      <Metric label="资源约束" value={resourceSummary(presentation?.resource_constraints)}/>
    </div><p className="studio-note">这里仅展示结果解释所需口径；完整 Confirmed Plan、字段来源和锁定理由位于“复现与审计”的高级证据。</p></section>
    {intelligence ? <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">Experiment Intelligence · {intelligence.rule_set_version}</span><h2>证据化实验结论</h2></div></div>{(["observation", "inference", "recommendation"] as const).map((kind) => <div className="insight-section" key={kind}><h3>{kind === "observation" ? "观察" : kind === "inference" ? "规则推断" : "建议（不会自动执行）"}</h3><ul className="insight-list">{intelligence.statements.filter((item) => item.kind === kind).map((item) => <li key={item.statement_id}><CheckCircle2 size={16}/><span>{item.message}<small>证据：{item.evidence.map((e) => `${e.source.entity_type}:${e.source.entity_id}${e.field ? ` · ${e.field}` : ""}`).join("；")}</small></span></li>)}</ul></div>)}{intelligence.limitations.map((item) => <p className="studio-note" key={item}>{item}</p>)}</section> : null}
    <OptimizationAdvisorCard insights={insights} loading={false} error={insightError}/>
  </div>;
}

function EvaluationTab({ runId, result, summary, metric: _metric }: { runId: string; result: ExperimentRunResult; summary: ReturnType<typeof useWorkflow>["summary"]; metric: string }) {
  const { evaluationArtifactsByModel, evaluationArtifactLoadingByModel, evaluationArtifactErrorByModel } = useWorkflow();
  const bestModel = result.best_model;
  useEffect(() => {
    if (bestModel && !evaluationArtifactsByModel[bestModel] && !evaluationArtifactLoadingByModel[bestModel] && !evaluationArtifactErrorByModel[bestModel]) void workflowStore.loadEvaluationArtifact(runId, bestModel);
  }, [bestModel, evaluationArtifactsByModel, evaluationArtifactErrorByModel, evaluationArtifactLoadingByModel, runId]);
  const taskType = summary?.run.presentation?.task_type ?? summary?.evaluation_summary?.models[0]?.task_type ?? "classification";
  const regression = String(taskType).includes("regression");
  const firstMetricLabel = regression ? "RMSE" : "Macro F1";
  const secondMetricLabel = regression ? "MAE" : "Accuracy";
  const validationReport = result.metrics._validation as { strategy?: string; display_name?: string; group_column?: string; fold_count?: number; warnings?: string[] } | undefined;
  return <div className="result-tab-stack">
    {validationReport?.strategy === "leave_one_group_out" ? <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">验证设计</span><h2>{validationReport.display_name ?? "留一组交叉验证 / Leave-One-Group-Out"}</h2></div></div><div className="studio-metric-strip"><Metric label="Group 字段" value={validationReport.group_column ?? "未记录"}/><Metric label="实际 Fold 数" value={validationReport.fold_count ?? "未记录"}/></div><p className="studio-note">每个 Group 依次作为验证集，其余 Group 用于训练；该策略未被降级。</p>{validationReport.warnings?.map((warning) => <div className="studio-alert warning" key={warning}>{warning}</div>)}</section> : null}
    <section className="studio-panel">
      <div className="studio-section-heading"><div><span className="studio-kicker">真实训练结果</span><h2>模型排行榜</h2></div></div>
      {result.ranking.length ? <div className="table-wrap studio-table-card"><table><thead><tr><th>排名</th><th>模型</th><th>{firstMetricLabel}</th><th>{secondMetricLabel}</th><th>CV均值</th><th>CV标准差</th><th>训练耗时</th><th>状态</th></tr></thead><tbody>
        {result.ranking.map((row) => { const scalar = summary?.evaluation_summary?.models.find((item) => item.model_id === row.model_id)?.scalar_metrics ?? {}; const stats = foldStats(result.metrics[row.model_id]?.best_fold_scores); const first = regression ? scalar.rmse : scalar.macro_f1 ?? (row.metric === "macro_f1" ? row.score : null); const second = regression ? scalar.mae : scalar.accuracy; return <tr key={row.model_id}><td>{row.rank}</td><td>{modelLabel(row.model_id, summary?.model_display_names)}</td><td>{formatScore(first)}</td><td>{formatScore(second)}</td><td>{formatScore(stats.mean ?? row.score)}</td><td>{formatScore(stats.std)}</td><td>{row.fit_time_sec.toFixed(2)} 秒</td><td>{row.model_id === result.best_model ? "最佳模型" : "完成"}</td></tr>; })}
      </tbody></table></div> : <p className="insight-empty">没有成功完成训练的模型。</p>}
    </section>
    <FlashConstraintResult result={result} modelNames={summary?.model_display_names ?? {}}/>
    <section className="studio-panel"><p className="studio-note">如需生成实验报告、模型包、部署验证或代码草案，请前往“实验交付”。</p></section>
    <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">交叉验证</span><h2>验证稳定性</h2></div></div><div className="validation-stability-list">{result.ranking.map((row) => { const scores = numericScores(result.metrics[row.model_id]?.best_fold_scores); const stats = foldStats(scores); return <article key={row.model_id}><strong>{modelLabel(row.model_id, summary?.model_display_names)}</strong><span>Mean {formatScore(stats.mean)}</span><span>Std {formatScore(stats.std)}</span><div>{scores.map((score, index) => <small key={index}>Fold {index + 1}：{formatScore(score)}</small>)}</div></article>; })}</div></section>
    <EvaluationOverview summary={summary?.evaluation_summary ?? null}/>
    {result.ranking.map((row) => {
      const light = summary?.evaluation_summary?.models.find((item) => item.model_id === row.model_id) ?? null;
      const params = parameterRows(row.best_params);
      return <section className="studio-panel" key={row.model_id}><div className="studio-section-heading"><div><h3>{modelLabel(row.model_id, summary?.model_display_names)}</h3><p>最佳参数以训练结果原值展示。</p></div></div>{params.length ? <div className="table-wrap studio-table-card"><table><thead><tr><th>参数</th><th>取值</th></tr></thead><tbody>{params.map((item) => <tr key={item.name}><td><code>{item.name}</code></td><td>{item.value}</td></tr>)}</tbody></table></div> : <p className="studio-note">该模型没有保存可展示的最佳参数。</p>}<ModelEvaluationPanel modelId={row.model_id} summary={light} response={evaluationArtifactsByModel[row.model_id] ?? null} loading={evaluationArtifactLoadingByModel[row.model_id] ?? false} error={evaluationArtifactErrorByModel[row.model_id] ?? null} onLoad={() => void workflowStore.loadEvaluationArtifact(runId, row.model_id)}/></section>;
    })}
  </div>;
}

function NoEvaluation() { return <section className="studio-panel empty-state"><AlertTriangle size={26}/><h2>本次实验未生成可评估模型</h2><p>请前往“复现与审计”查看失败原因、Compiler Feedback 和技术日志。</p></section>; }

function DeliveryTab({ result, runId: _runId, report, modelExport, packageManifest, deployment, codePreview, busy, onReport, onExport, onDownload, onValidate, onPreview }: {
  result: ExperimentRunResult; runId: string; report: AlgorithmReportManifest | null; modelExport: ModelExportRecord | null;
  packageManifest: ModelPackageManifest | null; deployment: DeploymentValidationArtifact | null; codePreview: DeploymentCodePreview | null;
  busy: boolean; onReport: (format: "html" | "markdown" | "json") => Promise<void>; onExport: () => Promise<void>; onDownload: () => Promise<void>; onValidate: () => Promise<void>; onPreview: () => Promise<void>;
}) {
  const artifact = result.metrics._final_model_artifact as { status?: string; error?: string } | undefined;
  const exportAvailable = artifact?.status === "available";
  const packageValid = modelExport?.status === "created" && packageManifest?.load_validation_status === "passed";
  const packageState = !modelExport ? (exportAvailable ? "未生成" : "生成失败") : modelExport.status === "missing" ? "文件缺失" : modelExport.status === "failed" ? "生成失败" : packageValid ? "已生成" : "校验失败";
  const packageGuidance = !exportAvailable
    ? "当前实验没有可交付的最终模型，请前往模型评估或复现与审计查看原因。"
    : !modelExport
      ? "尚未创建模型交付包，请先创建后再下载或进行部署验证。"
      : modelExport.status === "missing"
        ? "系统保留了模型包记录，但文件已不存在，请重新生成模型交付包。"
        : modelExport.status === "invalid"
          ? "模型包文件可能被修改或损坏，请重新生成后再下载。"
          : modelExport.status === "failed"
            ? "模型交付包生成失败，请查看复现与审计中的运行证据。"
            : packageValid
              ? "模型交付包已准备好，下一步可以下载，或继续进行部署验证。"
              : "模型包当前不可继续交付，请重新生成后再下载。";
  const blockedReason = packageValid ? "" : packageGuidance;
  const labelMappingComplete = packageManifest ? (Object.keys(packageManifest.label_mapping).length ? "完整" : "未记录映射") : "证据不足";
  const loadValidationLabel = packageManifest?.load_validation_status === "passed" ? "已通过" : packageManifest?.load_validation_status === "failed" ? "未通过" : "证据不足";
  const deploymentStatus = deployment ? "目标设备待验证" : "证据不足";
  const deploymentGuidance = !packageValid ? blockedReason : deployment ? "已完成模型包完整性和本地主机验证，下一步需要在目标设备上验证。" : "模型包有效，可以运行本地主机部署验证。";
  const previewGuidance = !packageValid ? blockedReason : codePreview ? "Preview 包已生成，可下载交给工程人员继续人工改造和设备验证。" : "模型包有效，可以生成参考调用示例和 C/C++ 接口草案。";
  return <div className="result-tab-stack">
    <section className="studio-panel">
      <div className="studio-section-heading"><div><span className="studio-kicker">交付物 1</span><h2>实验报告</h2><p>把实验事实整理成适合阅读、归档或系统审计的材料。</p></div><span className="studio-status-pill">{report ? "已生成" : "未生成"}</span></div>
      <div className="studio-metric-strip"><Metric label="HTML" value="适合浏览器阅读和汇报"/><Metric label="Markdown" value="适合技术文档或知识库"/><Metric label="JSON 证据包" value="适合系统读取和审计"/></div>
      <div className="studio-alert warning">实验报告不是临床有效性报告、法规合规报告或目标设备测试报告。</div>
      <div className="studio-actions"><button className="primary-button" disabled={busy} onClick={() => void onReport("html")}>生成 HTML</button><button className="secondary-button" disabled={busy} onClick={() => void onReport("markdown")}>生成 Markdown</button><button className="secondary-button" disabled={busy} onClick={() => void onReport("json")}>生成 JSON 证据包</button>{report ? <a className="secondary-button" href={`/api/reports/${encodeURIComponent(report.report_id)}/download`}>下载最近报告</a> : null}</div>
    </section>
    <section className="studio-panel">
      <div className="studio-section-heading"><div><span className="studio-kicker">交付物 2</span><h2>模型交付包</h2><p>把最终模型、输入输出规则和完整性证据整理成可下载交付物。</p></div><span className="studio-status-pill">{packageState}</span></div>
      <div className={`studio-alert ${packageValid ? "success" : "warning"}`}>{packageGuidance}</div>
      {modelExport ? <div className="studio-metric-strip"><Metric label="模型名称" value={modelLabel(modelExport.model_id)}/><Metric label="生成时间" value={new Date(modelExport.created_at).toLocaleString()}/><Metric label="文件大小" value={`${modelExport.file_size_kb} KB`}/><Metric label="Feature 数量" value={packageManifest?.features.length ?? "证据不足"}/><Metric label="Label mapping" value={labelMappingComplete}/><Metric label="加载校验" value={loadValidationLabel}/></div> : null}
      <div className="studio-actions"><button className="primary-button" disabled={busy || !exportAvailable} title={exportAvailable ? "创建可下载的模型交付包" : packageGuidance} onClick={() => void onExport()}>{modelExport ? "重新创建模型交付包" : "创建模型交付包"}</button><button className="secondary-button" disabled={busy || !packageValid} title={packageValid ? "下载受控 ZIP 模型交付包" : blockedReason} onClick={() => void onDownload()}>下载模型交付包</button></div>
      <details className="audit-raw-logs"><summary>高级信息与完整性证据</summary>{modelExport ? <div className="detail-fact-grid"><Metric label="Package ID" value={modelExport.package_id ?? modelExport.export_id}/><Metric label="Export ID" value={modelExport.export_id}/><Metric label="完整 checksum" value={modelExport.checksum || "证据不足"}/><Metric label="Manifest 摘要" value={modelExport.manifest_summary || "证据不足"}/><Metric label="证据等级" value={modelExport.evidence_level || "证据不足"}/><Metric label="生成器版本" value={packageManifest?.generator_version ?? "证据不足"}/><Metric label="内部错误详情" value={modelExport.error_message ?? modelExport.error ?? "无"}/></div> : <p className="studio-note">生成模型交付包后可查看 Package ID、checksum 和 Manifest 证据。</p>}{packageManifest ? <><h3>文件清单</h3><ul className="limitation-list">{packageManifest.files.map((file) => <li key={file.path}>{file.path} · {file.size_bytes} B · {file.sha256}</li>)}</ul><details><summary>Manifest JSON</summary><pre className="studio-log-block">{JSON.stringify(packageManifest, null, 2)}</pre></details></> : null}</details>
    </section>
    <section className="studio-panel">
      <div className="studio-section-heading"><div><span className="studio-kicker">交付物 3</span><h2>部署验证</h2><p>检查模型包完整性，并在当前电脑上进行初步运行测量。</p></div><span className="studio-status-pill">{deploymentStatus}</span></div>
      <div className="studio-alert warning">当前部署验证仅代表模型包完整性和本地主机验证，不代表目标医疗设备验证通过，也不代表可以直接量产。</div>
      <p className="studio-note">{deploymentGuidance}</p>
      <button className="primary-button" disabled={busy || !packageValid} title={packageValid ? "运行模型包完整性和本地主机验证" : blockedReason} onClick={() => void onValidate()}>运行部署验证</button>
      {deployment ? <div className="studio-metric-strip"><Metric label="模型文件大小参考" value={measurementLabel(deployment.flash)}/><Metric label="本地主机推理耗时 P50" value={deployment.host_inference.latency_ms_p50 == null ? "证据不足" : `${deployment.host_inference.latency_ms_p50.toFixed(3)} ms`}/><Metric label="RAM" value={measurementLabel(deployment.ram)}/><Metric label="目标设备" value="目标设备待验证"/></div> : null}
    </section>
    <section className="studio-panel">
      <div className="studio-section-heading"><div><span className="studio-kicker">交付物 4 · Preview</span><h2>部署代码 Preview</h2><p>生成参考调用示例和接口草案，帮助工程团队理解接入方式。</p></div><span className="studio-status-pill">{codePreview ? "已生成" : "未生成"}</span></div>
      <div className="studio-alert warning">部署代码 Preview 是帮助理解模型输入输出和接入方式的草案，不是生产级 C/C++ 代码，未经过目标设备编译和验证。</div>
      <div className="studio-metric-strip"><Metric label="Python" value="参考调用示例"/><Metric label="C/C++" value="接口草案"/><Metric label="ZIP" value="Preview 包"/></div>
      <p className="studio-note">{previewGuidance}</p>
      <div className="studio-actions"><button className="primary-button" disabled={busy || !packageValid} title={packageValid ? "生成参考调用示例和 C/C++ 接口草案" : blockedReason} onClick={() => void onPreview()}>生成 Python + C/C++ Preview</button>{codePreview && packageValid ? <a className="secondary-button" href={`/api/code-previews/${encodeURIComponent(codePreview.preview_id)}/download`}>下载 Preview 包</a> : <button className="secondary-button" disabled title={!packageValid ? blockedReason : "请先生成部署代码 Preview"}>下载 Preview 包</button>}</div>
    </section>
  </div>;
}

function FlashConstraintResult({ result, modelNames }: { result: ExperimentRunResult; modelNames: Record<string, string> }) {
  const raw = result.metrics._deployment_constraints;
  if (!raw || typeof raw !== "object") return null;
  const report = raw as { flash_limit_enabled?: boolean; flash_limit_kb?: number | null; flash_evaluations?: Record<string, { actual_flash_kb?: number; limit_kb?: number | null; satisfied?: boolean; measurement?: string }> };
  if (!report.flash_limit_enabled) return null;
  const rows = Object.entries(report.flash_evaluations ?? {});
  return <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">设备部署约束</span><h2>Flash 存储检查</h2><p>测量对象为模型推理所需的完整序列化部署对象；超限模型不进入最终排名。</p></div></div><div className="studio-metric-strip"><Metric label="Flash 上限" value={`${report.flash_limit_kb ?? "未记录"} KB`}/><Metric label="检查模型" value={rows.length}/><Metric label="过滤模型" value={rows.filter(([, item]) => item.satisfied === false).length}/></div>{rows.length ? <div className="table-wrap studio-table-card"><table><thead><tr><th>模型</th><th>实际 Flash</th><th>限制</th><th>状态</th><th>过滤原因</th></tr></thead><tbody>{rows.map(([modelId, item]) => <tr key={modelId}><td>{modelLabel(modelId, modelNames)}</td><td>{item.actual_flash_kb ?? "未记录"} KB</td><td>{item.limit_kb ?? report.flash_limit_kb ?? "未记录"} KB</td><td>{item.satisfied === false ? "已过滤" : "满足约束"}</td><td>{item.satisfied === false ? `实际 Flash ${item.actual_flash_kb} KB 超过部署限制 ${item.limit_kb ?? report.flash_limit_kb} KB` : "—"}</td></tr>)}</tbody></table></div> : <p className="studio-note">尚未产生可测量的模型部署对象。</p>}</section>;
}

function AuditTab({ result, compileFeedback, agentContext, runId, fallbackLogs, failedModelIds, modelNames, navigate, source, presentation, reproducibility }: { result: ExperimentRunResult | null; compileFeedback: CompileFeedback | null; agentContext: AgentSessionDetail | null; runId: string; fallbackLogs: string[]; failedModelIds: string[]; modelNames: Record<string, string>; navigate: (page: PageKey) => void; source: ReturnType<typeof useWorkflow>["experimentSource"]; presentation: ResultPresentationContext | undefined; reproducibility: ReproducibilityManifest | null }) {
  const logs = result?.logs.length ? result.logs : fallbackLogs;
  const failedModels = result?.failed_models ?? failedModelIds.map((modelId) => ({ model_id: modelId, error: "后端未提供该模型的详细失败原因。" }));
  return <div className="result-tab-stack">
    {!result ? <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">失败摘要</span><h2>实验未生成可评估结果</h2></div></div><div className="studio-metric-strip"><Metric label="运行编号" value={runId}/><Metric label="失败模型" value={failedModels.length}/></div><p className="studio-note">请先根据下方运行记录检查失败原因；修改方案需要返回详细方案或实验设计。</p><div className="studio-actions"><button className="secondary-button" type="button" onClick={() => navigate("run")}>返回运行页</button><button className="secondary-button" type="button" onClick={() => navigate("plan")}>返回详细方案</button></div></section> : null}
    {agentContext ? <AgentRunContextCard detail={agentContext} runId={runId}/> : null}
    <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">可信度与复现摘要</span><h2>复现证据状态</h2></div><span className={`studio-status-pill ${reproducibility?.evidence_status === "complete" ? "success" : "warning"}`}>{reproducibility?.evidence_status === "complete" ? "完整" : "证据不足"}</span></div><div className="studio-metric-strip">
      <Metric label="Plan ID / Revision" value={source ? `${source.plan_id} / ${source.revision}` : "未保存"}/>
      <Metric label="Dataset Hash" value={evidenceState(reproducibility?.dataset_sha256)}/>
      <Metric label="Plan / YAML Hash" value={reproducibility?.confirmed_plan_sha256 && reproducibility?.compiled_yaml_sha256 ? "已记录" : "缺失"}/>
      <Metric label="Random Seed" value={evidenceState(reproducibility?.random_seed)}/>
      <Metric label="Split Fingerprint" value={evidenceState(reproducibility?.split_fingerprint)}/>
      <Metric label="Validation / Group" value={`${validationLabel(presentation?.validation)} / ${presentation?.group ?? "未设置"}`}/>
      <Metric label="Stop Reason" value={agentContext?.session.stop_resolution?.primary_reason ?? (result?.status === "failed" ? "执行失败" : "非 Agent Run")}/>
      <Metric label="失败 / 过滤 / 调整" value={`${failedModels.length} / ${compileFeedback?.filtered_models.length ?? 0} / ${compileFeedback?.validation_adjustments.length ?? 0}`}/>
    </div>{reproducibility?.limitations.map((item) => <div className="studio-alert warning" key={item}>{item}</div>)}</section>
    <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">编译与执行</span><h2>执行一致性</h2></div></div>
      {compileFeedback ? <div className="studio-metric-strip"><Metric label="方案模型数" value={compileFeedback.recommended_models.length}/><Metric label="实际执行模型数" value={compileFeedback.executed_models.length}/><Metric label="过滤模型数" value={compileFeedback.filtered_models.length}/><Metric label="验证调整数" value={compileFeedback.validation_adjustments.length}/></div> : <p className="studio-note">该历史实验未保存编译反馈。</p>}
    </section>
    {compileFeedback?.validation_adjustments.length ? <section className="studio-panel"><h2>验证策略差异</h2><div className="audit-difference-list">{compileFeedback.validation_adjustments.map((item) => <AuditDifference key={item.field} label={item.field === "validation.strategy" ? "验证策略" : "分组字段"} planned={validationLabel(item.original_value)} actual={validationLabel(item.compiled_value)} reason={item.reason} impact="数据划分方法发生变化，可能改变评估语义和结果可比性。" advice="涉及主体隔离时请停止使用该结果，并返回实验设计选择可真实执行的分组验证。" />)}</div></section> : null}
    {compileFeedback?.filtered_models.length ? <section className="studio-panel"><h2>模型过滤差异</h2><div className="audit-difference-list">{compileFeedback.filtered_models.map((item) => <AuditDifference key={item.id} label={item.display_name || modelLabel(item.id, modelNames)} planned="计划执行" actual="未执行" reason={item.reason} impact="实际模型比较范围缩小，最佳模型只从剩余模型中产生。" advice="确认剩余模型满足实验目的；否则调整依赖、资源约束或模型范围后重新运行。" />)}</div></section> : null}
    {failedModels.length ? <section className="studio-panel"><h2>失败模型</h2><ul className="insight-list warning-list">{failedModels.map((item) => { const error = describeTechnicalMessage(item.error, "该模型训练未完成，请查看技术日志或重新运行实验。"); return <li key={item.model_id}><AlertTriangle size={16}/><span><strong>{modelLabel(item.model_id, modelNames)}</strong>：{error.message}{error.nextStep ? ` 下一步：${error.nextStep}` : ""}</span></li>; })}</ul></section> : null}
    <details className="studio-panel audit-raw-logs"><summary><FileText size={18}/>高级证据：Confirmed Plan、Manifest、Compiler 与完整日志</summary>{source ? <ExperimentSourceCard source={source}/> : <p className="studio-note">该历史实验没有保存 Confirmed Plan。</p>}<h3>Compile Feedback JSON</h3><pre className="studio-log-block">{compileFeedback ? JSON.stringify(compileFeedback, null, 2) : "未保存"}</pre><h3>Manifest JSON</h3><pre className="studio-log-block">{reproducibility ? JSON.stringify(reproducibility, null, 2) : "未保存"}</pre><h3>完整技术日志（{logs.length} 条）</h3><pre className="studio-log-block">{logs.length ? logs.join("\n") : "该实验没有保存运行日志。"}</pre></details>
  </div>;
}
function AuditDifference({ label, planned, actual, reason, impact, advice }: { label: string; planned: string; actual: string; reason: string; impact: string; advice: string }) { return <article><strong>{label}</strong><span><b>方案值</b>{planned}</span><span><b>实际执行值</b>{actual}</span><p><b>调整原因</b>{reason}</p><p><b>影响</b>{impact}</p><p><b>建议操作</b>{advice}</p></article>; }

function EmptyState({ navigate, failed = false }: { navigate: (page: PageKey) => void; failed?: boolean }) {
  return <section className="studio-panel empty-state"><FileText size={28}/><h2>{failed ? "实验执行失败" : "还没有可查看的实验结果"}</h2><p>{failed ? "请在复现与审计中查看失败原因。" : "请先完成实验方案确认并运行实验。"}</p><button className="primary-button" type="button" onClick={() => navigate("feature")}>返回实验设计</button></section>;
}

function Metric({ label, value }: { label: string; value: string | number }) { return <div className="studio-metric"><span>{label}</span><strong>{value}</strong></div>; }
function formatScore(value?: number | null) { return typeof value === "number" && Number.isFinite(value) ? value.toFixed(4) : "暂无"; }
function numericScores(value: unknown) { return Array.isArray(value) ? value.filter((item): item is number => typeof item === "number" && Number.isFinite(item)) : []; }
function foldStats(value: unknown) { const scores = numericScores(value); if (!scores.length) return { mean: null, std: null }; const mean = scores.reduce((sum, item) => sum + item, 0) / scores.length; const std = Math.sqrt(scores.reduce((sum, item) => sum + (item - mean) ** 2, 0) / scores.length); return { mean, std }; }
function recommendationLabel(value: AnalysisReport["recommendation"]) { return ({ save_model: "建议保存模型", accept_with_warning: "满足性能要求，但需关注风险", optimize: "建议继续优化", review_risk: "建议先复核风险", no_valid_model: "暂无有效模型" } as Record<string, string>)[value]; }
function resourceSummary(value?: Record<string, unknown>) { if (!value || !Object.keys(value).length) return "未记录"; const flash = value.flash_limit_enabled ? `Flash ${value.flash_limit_kb ?? "?"} KB` : "Flash 未限制"; return `${flash}；RAM ${value.ram_limit_enabled ? `${value.ram_limit_kb ?? "?"} KB` : "未启用"}`; }
function evidenceState(value: unknown) { return value === null || value === undefined || value === "" ? "缺失" : "已记录"; }
function measurementLabel(value: { status: string; value?: number | null; unit?: string | null }) {
  if (value.status === "measured" || value.status === "estimated") return `${value.value ?? "-"} ${value.unit ?? ""} · ${value.status === "measured" ? "已测量" : "估算"}`;
  return ({ unsupported: "不支持 / 证据不足", evidence_insufficient: "证据不足", target_device_validation_required: "目标设备待验证", not_comparable: "不可比较" } as Record<string, string>)[value.status] ?? "证据不足";
}
function messageOf(value: unknown, fallback: string) { return value instanceof Error ? value.message : fallback; }
