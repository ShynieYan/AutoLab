import { AlertTriangle, CheckCircle2, Download, FileArchive, GitBranch, RefreshCw, RotateCcw } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import type { PageKey } from "../app/App";
import {
  createDeploymentValidation, createDraftFromHistory, createModelExport, generateExperimentIntelligence,
  createAlgorithmReport, createDeploymentCodePreview,
  getLLMSettings, getRunAlgorithmReports, getDeploymentCodePreviews,
  getDeploymentValidation, getExperimentHistoryDetail, getExperimentIntelligence, getModelPackageManifest,
  getReproducibilityManifest, getReproductionPreflight, getRunLineage, getRunModelExports, getRunStatus,
  getRunSummary, getExperimentSuggestions, generateExperimentSuggestion, abandonExperimentSuggestion, createAdvisorCandidateDraft
} from "../api/client";
import { createSetupSession } from "../stores/setupSession";
import { workflowStore } from "../stores/workflowStore";
import type {
  AlgorithmReportManifest, DeploymentCodePreview, DeploymentValidationArtifact, ExperimentHistoryDetail, ExperimentIntelligenceReport, ExperimentSummaryResponse,
  LineageGraph, ModelExportRecord, ModelPackageManifest, ReproducibilityManifest, ReproductionPreflight, ExperimentSuggestion
} from "../types/p0";

export type ExperimentDetailTab = "overview" | "results" | "reports" | "advisor" | "reproducibility" | "lineage" | "model-package" | "deployment" | "intelligence" | "audit";

const tabs: Array<{ id: ExperimentDetailTab; label: string }> = [
  { id: "reports", label: "实验报告" },
  { id: "advisor", label: "AI 下一步建议" },
  { id: "overview", label: "实验概览" }, { id: "results", label: "实验结果" },
  { id: "reproducibility", label: "复现与证据" }, { id: "lineage", label: "Lineage 追溯" },
  { id: "model-package", label: "模型交付包" }, { id: "deployment", label: "部署验证" },
  { id: "intelligence", label: "智能结论" }, { id: "audit", label: "运行审计" }
];

type Props = {
  runId: string;
  initialTab: ExperimentDetailTab;
  navigate: (page: PageKey) => void;
  changeTab: (tab: ExperimentDetailTab) => void;
};

export function ExperimentDetailPage({ runId, initialTab, navigate, changeTab }: Props) {
  const [tab, setTab] = useState(initialTab);
  const [detail, setDetail] = useState<ExperimentHistoryDetail | null>(null);
  const [summary, setSummary] = useState<ExperimentSummaryResponse | null>(null);
  const [manifest, setManifest] = useState<ReproducibilityManifest | null>(null);
  const [preflight, setPreflight] = useState<ReproductionPreflight | null>(null);
  const [lineage, setLineage] = useState<LineageGraph | null>(null);
  const [exports, setExports] = useState<ModelExportRecord[]>([]);
  const [packageManifest, setPackageManifest] = useState<ModelPackageManifest | null>(null);
  const [deployment, setDeployment] = useState<DeploymentValidationArtifact | null>(null);
  const [intelligence, setIntelligence] = useState<ExperimentIntelligenceReport | null>(null);
  const [report, setReport] = useState<AlgorithmReportManifest | null>(null);
  const [reports, setReports] = useState<AlgorithmReportManifest[]>([]);
  const [codePreview, setCodePreview] = useState<DeploymentCodePreview | null>(null);
  const [codePreviews, setCodePreviews] = useState<DeploymentCodePreview[]>([]);
  const [llmEnabled, setLlmEnabled] = useState(false);
  const [suggestions, setSuggestions] = useState<ExperimentSuggestion[]>([]);
  const [loading, setLoading] = useState(true);
  const [errors, setErrors] = useState<Record<string, string | null>>({});
  const [busy, setBusy] = useState<string | null>(null);

  function errorFor(key: string, reason: unknown, fallback: string) {
    setErrors((current) => ({ ...current, [key]: reason instanceof Error ? reason.message : fallback }));
  }
  function clearError(key: string) { setErrors((current) => ({ ...current, [key]: null })); }

  useEffect(() => { setTab(initialTab); }, [initialTab]);
  useEffect(() => {
    let active = true;
    setLoading(true); setDetail(null); setSummary(null); setManifest(null); setPreflight(null); setLineage(null);
    setExports([]); setPackageManifest(null); setDeployment(null); setIntelligence(null); setReport(null); setReports([]); setCodePreview(null); setCodePreviews([]); setErrors({});
    getExperimentHistoryDetail(runId).then((value) => { if (active) setDetail(value); }).catch((reason) => active && errorFor("base", reason, "实验详情加载失败"))
      .finally(() => active && setLoading(false));
    getRunSummary(runId).then((value) => { if (active) setSummary(value); }).catch((reason) => active && errorFor("results", reason, "实验结果不可用"));
    getReproducibilityManifest(runId).then((value) => { if (active) setManifest(value); }).catch((reason) => active && errorFor("manifest", reason, "复现清单加载失败"));
    getRunLineage(runId).then((value) => { if (active) setLineage(value); }).catch((reason) => active && errorFor("lineage", reason, "Lineage 加载失败"));
    getRunModelExports(runId).then(async (value) => {
      if (!active) return; setExports(value);
      if (value[0]) {
        getModelPackageManifest(value[0].export_id).then((item) => active && setPackageManifest(item)).catch((reason) => active && errorFor("package", reason, "交付包 Manifest 加载失败"));
        if (value[0].deployment_validation_path) getDeploymentValidation(value[0].export_id).then((item) => active && setDeployment(item)).catch((reason) => active && errorFor("deployment", reason, "部署验证加载失败"));
        getDeploymentCodePreviews(value[0].export_id).then((items) => { if (active) { setCodePreviews(items); setCodePreview(items[0] ?? null); } }).catch((reason) => active && errorFor("code-preview-list", reason, "部署代码 Preview 历史加载失败"));
      }
    }).catch((reason) => active && errorFor("exports", reason, "模型交付包列表加载失败"));
    getExperimentIntelligence(runId).then((value) => { if (active) setIntelligence(value); }).catch((reason) => {
      if (active && !(reason instanceof Error && reason.message.includes("404"))) errorFor("intelligence", reason, "智能结论加载失败");
    });
    getLLMSettings().then((value) => { if (active) setLlmEnabled(value.effective_mode === "llm"); }).catch(() => { if (active) setLlmEnabled(false); });
    getRunAlgorithmReports(runId).then((items) => { if (active) { setReports(items); setReport(items[0] ?? null); } }).catch((reason) => active && errorFor("reports", reason, "报告历史加载失败"));
    getExperimentSuggestions(runId).then((items) => { if (active) setSuggestions(items); }).catch((reason) => active && errorFor("advisor", reason, "AI 建议加载失败"));
    return () => { active = false; };
  }, [runId]);

  function selectTab(next: ExperimentDetailTab) { setTab(next); changeTab(next); }
  const experiment = detail?.experiment;
  const result = summary?.result ?? null;
  const artifact = result?.metrics?._final_model_artifact as { status?: string; error?: string; model_id?: string } | undefined;
  const exportRule = useMemo(() => getExportRule(experiment?.status, experiment?.artifact_available, artifact), [artifact, experiment]);

  async function loadPreflight() {
    setBusy("preflight"); clearError("preflight");
    try { setPreflight(await getReproductionPreflight(runId)); } catch (reason) { errorFor("preflight", reason, "复现预检失败"); } finally { setBusy(null); }
  }
  async function createDraft() {
    setBusy("draft"); clearError("draft");
    try {
      const response = await createDraftFromHistory(runId);
      const session = { ...createSetupSession(response.dataset, response.review), controlMode: response.preview.control_mode, fieldDecisions: response.preview.decisions, planPreview: response.preview, planId: response.preview.plan_id, planRevision: response.preview.revision, planStatus: response.preview.status, capabilityCheck: response.preview.capability_check, confirmationStatus: "ready" as const, currentStage: "settings" as const };
      workflowStore.setDataset(response.dataset); workflowStore.setSetupSession(session); navigate("feature");
    } catch (reason) { errorFor("draft", reason, "无法创建复现草案"); } finally { setBusy(null); }
  }
  async function createExport() {
    if (!exportRule.available || !result?.best_model) return;
    setBusy("export"); clearError("export");
    try {
      const value = await createModelExport(runId, result.best_model); setExports((current) => [value, ...current]);
      setPackageManifest(await getModelPackageManifest(value.export_id));
    } catch (reason) { errorFor("export", reason, "模型交付包创建失败"); } finally { setBusy(null); }
  }
  async function validateDeployment() {
    if (!exports[0]) return;
    setBusy("deployment"); clearError("deployment");
    try { setDeployment(await createDeploymentValidation(exports[0].export_id)); } catch (reason) { errorFor("deployment", reason, "部署验证失败"); } finally { setBusy(null); }
  }
  async function generateIntelligence() {
    setBusy("intelligence"); clearError("intelligence");
    try { setIntelligence(await generateExperimentIntelligence(runId)); } catch (reason) { errorFor("intelligence", reason, "智能结论生成失败"); } finally { setBusy(null); }
  }
  async function generateReport(format: "html" | "markdown" | "json", includeLlmDraft: boolean) { setBusy("report"); clearError("report"); try { const value=await createAlgorithmReport(runId, format, includeLlmDraft); setReport(value); setReports((current)=>[value,...current.filter((item)=>item.report_id!==value.report_id)]); } catch (reason) { errorFor("report", reason, "报告生成失败"); } finally { setBusy(null); } }
  async function generateCodePreview(target: "python" | "c-interface" | "both") { if (!exports[0]) return; setBusy("code-preview"); clearError("code-preview"); try { const value=await createDeploymentCodePreview(exports[0].export_id, target); setCodePreview(value); setCodePreviews((current)=>[value,...current.filter((item)=>item.preview_id!==value.preview_id)]); } catch (reason) { errorFor("code-preview", reason, "部署代码 Preview 生成失败，可重试"); } finally { setBusy(null); } }
  async function generateAdvice(mode: "rule" | "llm", goal: string) { setBusy("advisor"); clearError("advisor"); try { const value = await generateExperimentSuggestion(runId, mode, goal); setSuggestions((current) => [value, ...current.filter((item) => item.suggestion_id !== value.suggestion_id)]); } catch (reason) { errorFor("advisor", reason, "AI 建议生成失败"); } finally { setBusy(null); } }
  async function abandonAdvice(id: string) { setBusy("advisor"); try { const value = await abandonExperimentSuggestion(id); setSuggestions((current) => current.map((item) => item.suggestion_id === id ? value : item)); } catch (reason) { errorFor("advisor", reason, "放弃建议失败"); } finally { setBusy(null); } }
  async function adviceToDraft(id: string, selected: string[]) { setBusy("advisor-draft"); clearError("advisor"); try { const response = await createAdvisorCandidateDraft(id, selected); const session = { ...createSetupSession(response.dataset, response.review), controlMode: response.preview.control_mode, fieldDecisions: response.preview.decisions, planPreview: response.preview, planId: response.preview.plan_id, planRevision: response.preview.revision, planStatus: response.preview.status, capabilityCheck: response.preview.capability_check, confirmationStatus: "ready" as const, currentStage: "confirmation" as const }; workflowStore.setDataset(response.dataset); workflowStore.setSetupSession(session); navigate("plan"); } catch (reason) { errorFor("advisor", reason, "建议未通过 Validator / Compiler 检查"); } finally { setBusy(null); } }
  function downloadManifest() {
    if (!manifest) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(manifest, null, 2)], { type: "application/json;charset=utf-8" }));
    const link = document.createElement("a"); link.href = url; link.download = `${runId}_reproducibility_manifest.json`; link.click(); URL.revokeObjectURL(url);
  }

  if (loading) return <div className="studio-page"><DetailSkeleton /></div>;
  if (!detail) return <div className="studio-page"><ErrorPanel message={errors.base ?? "实验不存在"} onRetry={() => location.reload()} /></div>;

  return <div className="studio-page experiment-detail-page">
    <nav className="experiment-breadcrumb" aria-label="面包屑"><button onClick={() => navigate("history")}>实验中心</button><span>/</span><span>{experiment?.experiment_name}</span><span>/</span><strong>{tabs.find((item) => item.id === tab)?.label}</strong></nav>
    <header className="studio-page-header experiment-detail-header"><div><span className="studio-kicker">统一实验详情</span><h1>{experiment?.experiment_name}</h1><p><code>{runId}</code> · {statusLabel(experiment?.status)}</p></div><div className="detail-header-actions"><button className="secondary-button" onClick={() => selectTab("reproducibility")}>创建复现实验</button>{exportRule.available ? <button className="primary-button" onClick={() => selectTab("model-package")}>模型交付</button> : null}</div></header>
    <div className="experiment-detail-tabs" role="tablist" aria-label="实验资产">
      {tabs.map((item) => <button role="tab" aria-selected={tab === item.id} className={tab === item.id ? "active" : ""} key={item.id} onClick={() => selectTab(item.id)}>{item.label}</button>)}
    </div>
    {errors.base ? <InlineError message={errors.base} /> : null}

    {tab === "overview" ? <Overview detail={detail} summary={summary} manifest={manifest} exports={exports} deployment={deployment} /> : null}
    {tab === "results" ? <Results summary={summary} error={errors.results} onRetry={() => location.reload()} /> : null}
    {tab === "reports" ? <><Reports report={report} busy={busy} error={errors.report ?? errors.reports} llmEnabled={llmEnabled} onGenerate={generateReport} /><ReportHistory values={reports} /></> : null}
    {tab === "advisor" ? <AdvisorPanel values={suggestions} llmEnabled={llmEnabled} busy={busy} error={errors.advisor} onGenerate={generateAdvice} onAbandon={abandonAdvice} onDraft={adviceToDraft} /> : null}
    {tab === "reproducibility" ? <Reproducibility manifest={manifest} preflight={preflight} errors={errors} busy={busy} onPreflight={loadPreflight} onDraft={createDraft} onDownload={downloadManifest} /> : null}
    {tab === "lineage" ? <Lineage graph={lineage} error={errors.lineage} /> : null}
    {tab === "model-package" ? <><ModelPackage rule={exportRule} exports={exports} manifest={packageManifest} error={errors.export ?? errors.exports ?? errors.package} busy={busy} onCreate={createExport} onDraft={() => selectTab("reproducibility")} /> <CodePreviewPanel hasExport={Boolean(exports[0])} value={codePreview} busy={busy} error={errors["code-preview"] ?? errors["code-preview-list"]} onGenerate={generateCodePreview} /><PreviewHistory values={codePreviews} /></> : null}
    {tab === "deployment" ? <Deployment value={deployment} hasExport={Boolean(exports[0])} error={errors.deployment} busy={busy} onValidate={validateDeployment} /> : null}
    {tab === "intelligence" ? <Intelligence value={intelligence} error={errors.intelligence} busy={busy} onGenerate={generateIntelligence} /> : null}
    {tab === "audit" ? <Audit detail={detail} summary={summary} manifest={manifest} /> : null}
  </div>;
}

function Overview({ detail, summary, manifest, exports, deployment }: { detail: ExperimentHistoryDetail; summary: ExperimentSummaryResponse | null; manifest: ReproducibilityManifest | null; exports: ModelExportRecord[]; deployment: DeploymentValidationArtifact | null }) {
  const item = detail.experiment; const presentation = summary?.run.presentation;
  return <div className="detail-tab-content"><section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">实验事实</span><h2>实验概览</h2></div></div><div className="detail-fact-grid">
    <Fact label="状态" value={statusLabel(item.status)} /><Fact label="任务类型" value={presentation?.task_type ?? item.task_type ?? "证据不足"} />
    <Fact label="数据集" value={presentation?.dataset_name ?? item.dataset_name ?? item.dataset_id ?? "证据不足"} /><Fact label="核心指标" value={presentation?.metric ?? item.metric ?? "证据不足"} />
    <Fact label="验证策略" value={presentation?.validation ?? "证据不足"} /><Fact label="最佳模型" value={item.best_model_display_name ?? item.best_model ?? "尚未产生"} />
    <Fact label="最佳分数" value={typeof item.best_score === "number" ? item.best_score.toFixed(4) : "尚未产生"} /><Fact label="控制方式" value={item.control_mode ?? "证据不足"} />
  </div></section><section className="asset-status-grid"><AssetStatus title="复现证据" state={manifest?.evidence_status === "complete" ? "完整" : "证据不足"} tab="reproducibility" /><AssetStatus title="模型交付包" state={exports.length ? `${exports.length} 个` : "尚未创建"} tab="model-package" /><AssetStatus title="部署验证" state={deployment ? "已有验证记录" : "尚未生成"} tab="deployment" /><AssetStatus title="智能结论" state="查看规则结论" tab="intelligence" /></section></div>;
}

function Results({ summary, error, onRetry }: { summary: ExperimentSummaryResponse | null; error?: string | null; onRetry: () => void }) {
  if (!summary) return <ErrorPanel message={error ?? "该实验尚未生成可展示的结果。"} onRetry={onRetry} />;
  const result = summary.result; const best = result.ranking.find((item) => item.model_id === result.best_model) ?? result.ranking[0];
  return <div className="detail-tab-content"><section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">后端保存结果</span><h2>实验结果</h2></div></div><div className="detail-fact-grid"><Fact label="最佳模型" value={summary.model_display_names?.[result.best_model ?? ""] ?? result.best_model ?? "尚未产生"} /><Fact label="核心指标" value={best?.metric ?? "证据不足"} /><Fact label="最佳分数" value={best ? best.score.toFixed(4) : "尚未产生"} /><Fact label="成功模型" value={result.ranking.length} /></div></section><section className="studio-panel"><h2>模型排行榜</h2>{result.ranking.length ? <div className="table-wrap studio-table-card"><table><thead><tr><th>排名</th><th>模型</th><th>指标</th><th>分数</th><th>训练耗时</th></tr></thead><tbody>{result.ranking.map((row) => <tr key={row.model_id}><td>{row.rank}</td><td>{summary.model_display_names?.[row.model_id] ?? row.model_id}</td><td>{row.metric}</td><td>{row.score.toFixed(4)}</td><td>{row.fit_time_sec.toFixed(2)} 秒</td></tr>)}</tbody></table></div> : <Empty text="没有成功完成训练的模型。" />}</section></div>;
}

function Reproducibility({ manifest, preflight, errors, busy, onPreflight, onDraft, onDownload }: { manifest: ReproducibilityManifest | null; preflight: ReproductionPreflight | null; errors: Record<string, string | null>; busy: string | null; onPreflight: () => void; onDraft: () => void; onDownload: () => void }) {
  if (!manifest) return <ErrorPanel message={errors.manifest ?? "复现证据尚未生成。"} />;
  const insufficient = manifest.evidence_status !== "complete";
  return <div className="detail-tab-content">{insufficient ? <div className="studio-alert warning"><AlertTriangle size={18} />该历史实验缺少完整复现证据，无法声明完整复现。</div> : <div className="studio-alert success"><CheckCircle2 size={18} />复现证据字段完整；实际复现仍需通过预检并重新确认方案。</div>}<section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">Reproducibility Manifest V1</span><h2>复现证据</h2></div><span className="studio-status-pill">{insufficient ? "证据不足" : "完整"}</span></div><div className="evidence-list"><Evidence label="Dataset SHA-256" value={manifest.dataset_sha256} /><Evidence label="Confirmed Plan Hash" value={manifest.confirmed_plan_sha256} /><Evidence label="Compiled YAML Hash" value={manifest.compiled_yaml_sha256} /><Evidence label="Random Seed" value={manifest.random_seed} /><Evidence label="Split Fingerprint" value={manifest.split_fingerprint} /><Evidence label="Split 类型" value={manifest.split_fingerprint_kind} /></div><h3>运行环境</h3><KeyValues values={manifest.runtime_environment} />{manifest.limitations.length ? <><h3>证据缺口</h3><ul className="limitation-list">{manifest.limitations.map((item) => <li key={item}>{item}</li>)}</ul></> : null}<div className="studio-actions"><button className="secondary-button" onClick={onDownload}><Download size={16} />下载复现清单 JSON</button><button className="secondary-button" disabled={busy !== null} onClick={onPreflight}>{busy === "preflight" ? "预检中…" : "运行复现预检"}</button><button className="primary-button" disabled={busy !== null} onClick={onDraft}>{busy === "draft" ? "创建中…" : "创建复现草案"}</button></div>{errors.preflight ? <InlineError message={errors.preflight} /> : null}{errors.draft ? <InlineError message={errors.draft} /> : null}</section>{preflight ? <section className="studio-panel"><h2>复现预检：{preflight.overall_status}</h2><div className="preflight-list">{preflight.checks.map((check) => <article key={check.field}><span className={`evidence-dot ${check.status}`} /><div><strong>{check.field}</strong><p>{check.message}</p></div><b>{check.status}</b></article>)}</div>{preflight.limitations.map((item) => <p className="studio-note" key={item}>{item}</p>)}</section> : null}</div>;
}

function Lineage({ graph, error }: { graph: LineageGraph | null; error?: string | null }) {
  if (!graph) return <ErrorPanel message={error ?? "Lineage 尚未生成。"} />;
  return <section className="studio-panel detail-tab-content"><div className="studio-section-heading"><div><span className="studio-kicker">Lineage V1</span><h2>实验资产追溯</h2></div><GitBranch /></div><div className="lineage-flow">{graph.entities.map((entity, index) => <div className="lineage-node" key={`${entity.entity_type}-${entity.entity_id}`}><small>{entity.entity_type}</small><strong>{entity.entity_id}</strong>{entity.content_sha256 ? <code>{entity.content_sha256.slice(0, 16)}…</code> : null}{index < graph.entities.length - 1 ? <span className="lineage-connector">→</span> : null}</div>)}</div>{graph.unresolved.length ? <div className="studio-alert warning">有 {graph.unresolved.length} 个历史节点证据不足，页面不会推断其内容。</div> : null}</section>;
}

type ExportRule = { available: boolean; reason: string };
function getExportRule(status?: string, evaluationAvailable?: boolean, artifact?: { status?: string; error?: string }): ExportRule {
  const normalized = status?.toLowerCase();
  if (normalized === "running" || normalized === "queued") return { available: false, reason: "实验尚未完成，不能创建模型交付包。" };
  if (normalized === "failed") return { available: false, reason: "实验运行失败，没有可交付的最终模型。" };
  if (!evaluationAvailable) return { available: false, reason: "评估产物缺失，无法确认模型交付条件。" };
  if (artifact?.status === "failed") return { available: false, reason: artifact.error ? `最终模型 Artifact 生成失败：${artifact.error}` : "最终模型 Artifact 生成失败。" };
  if (artifact?.status !== "available") return { available: false, reason: "历史实验缺少最终模型 Artifact，建议创建复现草案并重新运行。" };
  return { available: true, reason: "最终模型 Artifact 和评估产物可用，可以创建 Python 模型交付包。" };
}

function ModelPackage({ rule, exports, manifest, error, busy, onCreate, onDraft }: { rule: ExportRule; exports: ModelExportRecord[]; manifest: ModelPackageManifest | null; error?: string | null; busy: string | null; onCreate: () => void; onDraft: () => void }) {
  return <div className="detail-tab-content"><section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">Model Package Manifest V1</span><h2>模型交付包</h2></div><FileArchive /></div><div className={`studio-alert ${rule.available ? "success" : "warning"}`}>{rule.available ? <CheckCircle2 size={18} /> : <AlertTriangle size={18} />}{rule.reason}</div><div className="studio-actions"><button className="primary-button" disabled={!rule.available || busy !== null} onClick={onCreate}>{busy === "export" ? "正在创建…" : exports.length ? "重新创建交付包" : "创建模型交付包"}</button>{!rule.available ? <button className="secondary-button" onClick={onDraft}>查看复现与重新运行入口</button> : null}</div>{error ? <InlineError message={error} /> : null}</section>{exports.length ? <section className="studio-panel"><h2>已有交付包</h2>{exports.map((item) => <article className="export-record" key={item.export_id}><div><strong>{item.export_id}</strong><p>{item.model_id} · {new Date(item.created_at).toLocaleString()}</p></div><span className="studio-status-pill">{item.status}</span><code>{item.package_path}</code>{item.error ? <InlineError message={item.error} /> : null}</article>)}</section> : null}{manifest ? <section className="studio-panel"><h2>文件清单与加载校验</h2><div className="detail-fact-grid"><Fact label="模型格式" value={manifest.model_format} /><Fact label="加载验证" value={manifest.load_validation_status} /><Fact label="目标字段" value={manifest.target_name} /><Fact label="特征数量" value={manifest.features.length} /></div><div className="table-wrap studio-table-card"><table><thead><tr><th>文件</th><th>大小</th><th>SHA-256</th></tr></thead><tbody>{manifest.files.map((file) => <tr key={file.path}><td>{file.path}</td><td>{file.size_bytes} B</td><td><code>{file.sha256}</code></td></tr>)}</tbody></table></div>{manifest.limitations.map((item) => <p className="studio-note" key={item}>{item}</p>)}</section> : null}</div>;
}

function Deployment({ value, hasExport, error, busy, onValidate }: { value: DeploymentValidationArtifact | null; hasExport: boolean; error?: string | null; busy: string | null; onValidate: () => void }) {
  return <div className="detail-tab-content"><section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">Deployment Validation Artifact V1</span><h2>部署验证</h2></div><button className="primary-button" disabled={!hasExport || busy !== null} onClick={onValidate}>{busy === "deployment" ? "验证中…" : value ? "重新验证" : "运行部署验证"}</button></div>{!hasExport ? <div className="studio-alert warning">尚未创建模型交付包，不能运行部署验证。</div> : null}{error ? <InlineError message={error} /> : null}</section>{value ? <section className="studio-panel"><div className="detail-fact-grid"><Fact label="Flash" value={measurement(value.flash)} /><Fact label="主机延迟 P50" value={value.host_inference.status === "measured" && value.host_inference.latency_ms_p50 !== null ? `${value.host_inference.latency_ms_p50.toFixed(3)} ms（主机实测）` : "unsupported"} /><Fact label="RAM" value={measurement(value.ram)} /><Fact label="目标设备" value={measurement(value.target_device)} /><Fact label="包加载校验" value={value.package_load_valid ? "通过" : "未通过"} /><Fact label="输出校验" value={value.output_valid ? "通过" : "未通过"} /></div>{value.limitations.map((item) => <p className="studio-note" key={item}>{item}</p>)}</section> : <Empty text="尚未生成部署验证 Artifact。这里不会把主机结果声明为设备实测。" />}</div>;
}

function Intelligence({ value, error, busy, onGenerate }: { value: ExperimentIntelligenceReport | null; error?: string | null; busy: string | null; onGenerate: () => void }) {
  return <div className="detail-tab-content"><section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">Experiment Intelligence Report V1</span><h2>规则型智能结论</h2><p>结论只提供证据化建议，不会自动执行。</p></div><button className="secondary-button" disabled={busy !== null} onClick={onGenerate}><RefreshCw size={16} />{busy === "intelligence" ? "生成中…" : value ? "重新生成" : "生成结论"}</button></div>{error ? <InlineError message={error} /> : null}</section>{value ? <section className="intelligence-columns">{(["observation", "inference", "recommendation"] as const).map((kind) => <article className="studio-panel" key={kind}><h3>{kind === "observation" ? "观察" : kind === "inference" ? "规则推断" : "建议（不自动执行）"}</h3>{value.statements.filter((item) => item.kind === kind).map((item) => <div className={`intelligence-statement ${item.severity}`} key={item.statement_id}><strong>{item.message}</strong><small>{item.evidence.map((e) => `${e.source.entity_type}:${e.source.entity_id}${e.field ? ` · ${e.field}` : ""}`).join("；") || "未提供证据引用"}</small></div>)}</article>)}</section> : <Empty text="尚未生成智能结论。" />}</div>;
}

function Audit({ detail, summary, manifest }: { detail: ExperimentHistoryDetail; summary: ExperimentSummaryResponse | null; manifest: ReproducibilityManifest | null }) {
  const result = summary?.result;
  return <div className="detail-tab-content"><section className="studio-panel"><h2>运行标识与时间线</h2><div className="detail-fact-grid"><Fact label="Run ID" value={detail.experiment.run_id} /><Fact label="Plan ID" value={detail.experiment.plan_id ?? "未保存"} /><Fact label="Plan Revision" value={detail.experiment.plan_revision ?? "未保存"} /><Fact label="状态" value={statusLabel(detail.experiment.status)} /></div><div className="audit-timeline">{detail.timeline.map((item) => <article key={item.code}><span className={`evidence-dot ${item.status}`} /><div><strong>{item.label}</strong><small>{item.occurred_at ? new Date(item.occurred_at).toLocaleString() : "时间未保存"} · {item.source ?? "来源未保存"}</small></div></article>)}</div></section><section className="studio-panel"><h2>Compile Feedback 与失败模型</h2>{manifest?.compile_feedback ? <pre className="studio-log-block">{JSON.stringify(manifest.compile_feedback, null, 2)}</pre> : <p className="studio-note">该实验未保存 Compile Feedback。</p>}{result?.failed_models?.length ? <ul className="limitation-list">{result.failed_models.map((item) => <li key={item.model_id}><strong>{item.model_id}</strong>：{item.error}</li>)}</ul> : <p className="studio-note">没有记录失败模型。</p>}</section><details className="studio-panel audit-raw-logs"><summary>技术日志（{result?.logs.length ?? 0} 条）</summary><pre className="studio-log-block">{result?.logs.join("\n") || "该实验没有保存运行日志。"}</pre></details></div>;
}

function AdvisorPanel({ values, llmEnabled, busy, error, onGenerate, onAbandon, onDraft }: { values: ExperimentSuggestion[]; llmEnabled: boolean; busy: string | null; error?: string | null; onGenerate: (mode: "rule" | "llm", goal: string) => void; onAbandon: (id: string) => void; onDraft: (id: string, selected: string[]) => void }) {
  const [goal, setGoal] = useState(""); const value = values[0] ?? null;
  const [selected, setSelected] = useState<string[]>([]);
  useEffect(() => { setSelected(value?.proposed_changes.filter((item) => !["models", "search_budget", "metric", "validation"].includes(item.field)).map((item) => item.change_id) ?? []); }, [value?.suggestion_id]);
  function download() { if (!value) return; const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: "application/json" })); const link = document.createElement("a"); link.href = url; link.download = `${value.suggestion_id}.json`; link.click(); URL.revokeObjectURL(url); }
  return <div className="detail-tab-content"><section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">LLM 实验建议协议 V1</span><h2>AI 下一步实验建议</h2><p>只发送后端摘要；建议不会启动 Run、创建 Agent Action 或自动确认方案。</p></div><span className="studio-status-pill">{llmEnabled ? "LLM 已启用" : "规则模式"}</span></div><div className="studio-alert warning">LLM 生成建议草案，需人工确认。</div><label>本轮实验目标说明<textarea rows={3} maxLength={2000} value={goal} onChange={(event) => setGoal(event.target.value)} placeholder="可选：说明希望下一轮验证的问题" /></label><div className="studio-actions"><button className="secondary-button" disabled={busy !== null} onClick={() => onGenerate("rule", goal)}>使用规则生成</button><button className="primary-button" title={llmEnabled ? "基于安全摘要生成结构化建议" : "请先配置并测试 LLM 设置"} disabled={!llmEnabled || busy !== null} onClick={() => onGenerate("llm", goal)}>{busy === "advisor" ? "生成中…" : "使用 LLM 生成"}</button></div>{!llmEnabled ? <p className="studio-note">请先配置 LLM 设置；规则建议仍可使用。</p> : null}{error ? <InlineError message={error} /> : null}</section>{value ? <section className="studio-panel"><div className="studio-section-heading"><div><h2>建议结果</h2><p><code>{value.suggestion_id}</code> · {new Date(value.created_at).toLocaleString()}</p></div><span className={`studio-status-pill ${value.can_create_draft ? "" : "warning"}`}>{suggestionStatusLabel(value.status)}</span></div>{value.fallback_reason ? <div className="studio-alert warning">{value.fallback_reason}</div> : null}<h3>主要问题与观察</h3><div className="preflight-list">{value.observations.map((item, index) => <article key={`${item.kind}-${index}`}><span className="evidence-dot recorded"/><div><strong>{observationLabel(item.kind)}</strong><p>{item.message}</p><small>证据：{item.evidence.map(advisorEvidenceLabel).join("、") || "未提供"}</small></div></article>)}</div><h3>建议修改（不可执行草稿）</h3>{value.proposed_changes.map((item) => <label className="advisor-change" key={item.change_id}><input type="checkbox" disabled={!value.can_create_draft} checked={selected.includes(item.change_id)} onChange={() => setSelected((current) => current.includes(item.change_id) ? current.filter((id) => id !== item.change_id) : [...current, item.change_id])}/><span><strong>{advisorFieldLabel(item.field)} · {advisorOperationLabel(item.operation)}</strong><small>{item.reason}</small></span></label>)}<h3>风险与禁止项检测</h3>{value.risks.length ? <ul className="limitation-list">{value.risks.map((item) => <li key={item}>{item}</li>)}</ul> : <p className="studio-note">未识别额外风险。</p>}<div className={`studio-alert ${value.forbidden_changes_detected.length ? "danger" : "success"}`}>{value.forbidden_changes_detected.length ? `已拒绝禁止修改：${value.forbidden_changes_detected.map(advisorFieldLabel).join("、")}` : "未检测到目标字段、分组字段、运行或 Agent 等禁止修改。"}</div><h3>证据引用</h3><div className="evidence-list">{value.evidence_references.map((item) => <Evidence key={item.source} label={advisorEvidenceLabel(item.source)} value={item.summary}/>)}</div><div className="studio-actions"><button className="primary-button" disabled={!value.can_create_draft || !selected.length || busy !== null} onClick={() => onDraft(value.suggestion_id, selected)}>{busy === "advisor-draft" ? "校验中…" : "创建实验草稿"}</button><button className="secondary-button" onClick={download}>下载建议 JSON</button><button className="secondary-button" disabled={busy !== null || value.status !== "draft"} onClick={() => onAbandon(value.suggestion_id)}>放弃建议</button></div><p className="studio-note">下一步固定进入实验方案预览；必须由用户检查并确认后，运行入口才会开放。</p></section> : <Empty text="尚未生成下一步建议。" />}</div>;
}

function observationLabel(value: string) { return ({ observed_fact: "已观察事实", inferred_issue: "推断问题", recommendation: "建议" } as Record<string, string>)[value] ?? "建议说明"; }
function suggestionStatusLabel(value: string) { return ({ draft: "待人工确认", rejected: "已拒绝", converted: "已转为草稿", abandoned: "已放弃" } as Record<string, string>)[value] ?? value; }
function advisorOperationLabel(value: string) { return ({ replace: "替换建议", increase: "增加建议", decrease: "减少建议", review: "人工复核", create: "创建建议" } as Record<string, string>)[value] ?? "调整建议"; }
function advisorFieldLabel(value: string) { return ({ models: "候选模型范围", search_budget: "搜索预算", metric: "评价指标", validation: "验证策略", reproduce: "复现实验", model_package: "模型交付包", deployment_validation: "部署验证", data_risk_review: "数据风险复核", target: "目标字段", group: "分组字段", features: "特征字段", confirmed_plan: "已确认方案", run: "运行实验", agent: "Agent" } as Record<string, string>)[value] ?? "不支持的修改项"; }
function advisorEvidenceLabel(value: string) { return ({ dataset_summary: "数据集摘要", experiment_summary: "实验设计摘要", results_summary: "结果摘要", failed_models: "失败模型记录", compile_feedback_summary: "编译反馈摘要", reproducibility_summary: "复现证据摘要", confirmed_plan: "已确认方案摘要", user_goal: "用户实验目标" } as Record<string, string>)[value] ?? "后端证据摘要"; }

function Reports({report,busy,error,llmEnabled,onGenerate}:{report:AlgorithmReportManifest|null;busy:string|null;error?:string|null;llmEnabled:boolean;onGenerate:(format:"html"|"markdown"|"json",includeLlm:boolean)=>void}) { const [format,setFormat]=useState<"html"|"markdown"|"json">("html"),[llm,setLlm]=useState(false); return <div className="detail-tab-content"><section className="studio-panel"><span className="studio-kicker">算法实验报告 V1 · Alpha</span><h2>导出实验报告</h2><p className="studio-note">报告由后端事实生成，不包含原始数据行或患者标识。LLM 文案只作为草稿，不能替代事实，必须人工确认。</p><div className="studio-actions"><select aria-label="报告格式" value={format} onChange={e=>setFormat(e.target.value as typeof format)}><option value="html">HTML 报告</option><option value="markdown">Markdown 报告</option><option value="json">JSON 证据包</option></select><label><input type="checkbox" disabled={!llmEnabled} checked={llmEnabled&&llm} onChange={e=>setLlm(e.target.checked)}/> 使用 LLM 文案草稿</label><button className="primary-button" disabled={busy!==null} onClick={()=>onGenerate(format,llmEnabled&&llm)}>{busy==="report"?"正在生成报告…":"生成并导出报告"}</button></div>{!llmEnabled?<p className="studio-note">当前为规则报告模式；无需 LLM 也可以生成完整事实报告。</p>:<p className="studio-note">LLM 已启用；勾选后只会增加“需人工确认”的文案草稿。</p>}{error?<InlineError message={error}/>:null}</section>{report?<section className="studio-panel"><h2>报告已生成</h2><div className="detail-fact-grid"><Fact label="报告 ID" value={report.report_id}/><Fact label="格式" value={reportFormatLabel(report.report_format)}/><Fact label="生成方式" value={report.generated_by==="llm_draft"?"包含 LLM 草稿（需人工确认）":"规则生成"}/><Fact label="生成时间" value={new Date(report.generated_at).toLocaleString()}/><Fact label="文件大小" value={`${report.file_size_bytes} B`}/></div><h3>限制说明</h3><ul className="limitation-list">{report.limitations.map(x=><li key={x}>{x}</li>)}</ul><a className="primary-button" href={`/api/reports/${encodeURIComponent(report.report_id)}/download`}>下载 {reportFormatLabel(report.report_format)}</a></section>:null}</div> }
function CodePreviewPanel({hasExport,value,busy,error,onGenerate}:{hasExport:boolean;value:DeploymentCodePreview|null;busy:string|null;error?:string|null;onGenerate:(target:"python"|"c-interface"|"both")=>void}) { return <section className="studio-panel"><span className="studio-kicker">部署代码交接草案 V1 · Preview</span><h2>部署代码生成 Preview</h2><div className="studio-alert warning">仅用于交接和人工改造；未经过目标设备编译或设备性能验证，不代表生产可用、设备部署完成、RAM/延迟验证通过或数值一致性验证通过。</div>{!hasExport?<p>请先创建模型交付包，再生成部署代码 Preview。</p>:<div className="studio-actions"><button className="secondary-button" disabled={busy!==null} onClick={()=>onGenerate("python")}>生成 Python 推理示例</button><button className="secondary-button" disabled={busy!==null} onClick={()=>onGenerate("c-interface")}>生成 C 接口草案</button><button className="primary-button" disabled={busy!==null} onClick={()=>onGenerate("both")}>{busy==="code-preview"?"正在生成 Preview…":"生成全部并打包 ZIP"}</button></div>}{error?<><InlineError message={error}/><p className="studio-note">请检查模型交付包是否完整，然后重试。</p></>:null}{value?<><h3>Preview 已生成</h3><div className="detail-fact-grid"><Fact label="Preview ID" value={value.preview_id}/><Fact label="目标内容" value={previewTargetLabel(value.target_language)}/><Fact label="文件数量" value={value.files.length}/><Fact label="生成器版本" value={value.generator_version}/></div><h3>文件与校验值</h3><div className="table-wrap studio-table-card"><table><thead><tr><th>文件</th><th>大小</th><th>SHA-256</th></tr></thead><tbody>{value.files.map(f=><tr key={f.path}><td>{f.path}</td><td>{f.size_bytes} B</td><td><code>{f.sha256}</code></td></tr>)}</tbody></table></div><h3>警告</h3><ul className="limitation-list">{value.warnings.map(x=><li key={x}>{x}</li>)}</ul><h3>限制说明</h3><ul className="limitation-list">{value.limitations.map(x=><li key={x}>{x}</li>)}</ul><a className="secondary-button" href={`/api/code-previews/${encodeURIComponent(value.preview_id)}/download`}>下载部署说明与代码 ZIP</a></>:null}</section> }
function ReportHistory({values}:{values:AlgorithmReportManifest[]}) { if(!values.length)return null; return <section className="studio-panel"><h2>历史报告</h2><div className="table-wrap studio-table-card"><table><thead><tr><th>报告 ID</th><th>格式</th><th>生成方式</th><th>时间</th><th>下载</th></tr></thead><tbody>{values.map(item=><tr key={item.report_id}><td><code>{item.report_id}</code></td><td>{reportFormatLabel(item.report_format)}</td><td>{item.generated_by==="llm_draft"?"LLM 草稿（需人工确认）":"规则生成"}</td><td>{new Date(item.generated_at).toLocaleString()}</td><td><a href={`/api/reports/${encodeURIComponent(item.report_id)}/download`}>下载</a></td></tr>)}</tbody></table></div></section> }
function PreviewHistory({values}:{values:DeploymentCodePreview[]}) { if(!values.length)return null; return <section className="studio-panel"><h2>历史部署代码 Preview</h2><div className="table-wrap studio-table-card"><table><thead><tr><th>Preview ID</th><th>内容</th><th>时间</th><th>文件数</th><th>下载</th></tr></thead><tbody>{values.map(item=><tr key={item.preview_id}><td><code>{item.preview_id}</code></td><td>{previewTargetLabel(item.target_language)}</td><td>{new Date(item.generated_at).toLocaleString()}</td><td>{item.files.length}</td><td><a href={`/api/code-previews/${encodeURIComponent(item.preview_id)}/download`}>下载 ZIP</a></td></tr>)}</tbody></table></div></section> }
function reportFormatLabel(value:AlgorithmReportManifest["report_format"]){return value==="html"?"HTML 报告":value==="markdown"?"Markdown 报告":"JSON 证据包"} function previewTargetLabel(value:DeploymentCodePreview["target_language"]){return value==="python"?"Python 推理示例":value==="c-interface"?"C 接口草案":"Python + C 接口草案"}
function Fact({ label, value }: { label: string; value: string | number }) { return <div className="detail-fact"><span>{label}</span><strong>{value}</strong></div>; }
function Evidence({ label, value }: { label: string; value: unknown }) { return <div className="evidence-row"><span>{label}</span><code>{value === null || value === undefined || value === "" ? "evidence-insufficient" : String(value)}</code></div>; }
function KeyValues({ values }: { values: Record<string, string> }) { return Object.keys(values).length ? <div className="evidence-list">{Object.entries(values).map(([key, value]) => <Evidence key={key} label={key} value={value} />)}</div> : <p className="studio-note">环境信息未保存。</p>; }
function AssetStatus({ title, state, tab: _tab }: { title: string; state: string; tab: ExperimentDetailTab }) { return <article className="asset-status-card"><span>{title}</span><strong>{state}</strong></article>; }
function InlineError({ message }: { message: string }) { return <div className="studio-alert danger" role="alert"><AlertTriangle size={18} />{message}</div>; }
function ErrorPanel({ message, onRetry }: { message: string; onRetry?: () => void }) { return <section className="studio-panel empty-state"><AlertTriangle size={26} /><h2>内容暂不可用</h2><p>{message}</p>{onRetry ? <button className="secondary-button" onClick={onRetry}>重试</button> : null}</section>; }
function Empty({ text }: { text: string }) { return <section className="studio-panel empty-state"><p>{text}</p></section>; }
function DetailSkeleton() { return <><div className="detail-skeleton wide" /><div className="detail-skeleton" /><div className="detail-skeleton tall" /></>; }
function statusLabel(value?: string) { return ({ completed: "已完成", failed: "失败", running: "进行中", queued: "等待运行" } as Record<string, string>)[value?.toLowerCase() ?? ""] ?? value ?? "未知"; }
function measurement(value: { status: string; value?: number | null; unit?: string | null }) { return value.status === "measured" || value.status === "estimated" ? `${value.value ?? "-"} ${value.unit ?? ""}（${value.status}）` : value.status; }
