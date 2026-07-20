import { ArrowRight, Download, GitCompareArrows, History, RefreshCw, RotateCcw } from "lucide-react";
import { useEffect, useState } from "react";
import type { PageKey } from "../app/App";
import { compareExperiments, createDraftFromHistory, getExperimentHistory, getExperimentHistoryDetail, getReproducibilityManifest, getRunSummary } from "../api/client";
import { comparisonRows, controlModeLabel, formatHistoryValue, historyStatusLabel, recordedTimeline } from "../components/history/historyPresentation";
import { createSetupSession } from "../stores/setupSession";
import { workflowStore } from "../stores/workflowStore";
import type { ExperimentComparisonResponse, ExperimentHistoryDetail, ExperimentHistoryItem } from "../types/p0";

export function ExperimentHistoryPage({ navigate }: { navigate: (page: PageKey) => void }) {
  const [items, setItems] = useState<ExperimentHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [sort, setSort] = useState("created_desc");
  const [detail, setDetail] = useState<ExperimentHistoryDetail | null>(null);
  const [comparison, setComparison] = useState<ExperimentComparisonResponse | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load(nextPage = page) {
    setLoading(true); setError(null);
    try { const response = await getExperimentHistory({ query, status, sort, page: nextPage, page_size: 20 }); setItems(response.items); setTotal(response.total); setPage(response.page); }
    catch (reason) { setError(errorText(reason, "实验历史加载失败")); }
    finally { setLoading(false); }
  }
  useEffect(() => { void load(1); }, []);

  function toggle(id: string) { setSelected((current) => current.includes(id) ? current.filter((item) => item !== id) : current.length < 2 ? [...current, id] : [current[1], id]); }
  async function openResults(runId: string) { try { const summary = await getRunSummary(runId); workflowStore.setRunStatus({ run_id: runId, experiment_id: summary.run.experiment_id, status: summary.run.status.toLowerCase() as "completed" | "failed", current_stage: "completed", current_model: summary.result.best_model, completed_models: summary.result.ranking.map((item) => item.model_id), failed_models: summary.result.failed_models.map((item) => item.model_id), log_lines: summary.result.logs }); workflowStore.setSummary(summary); navigate("results"); } catch (reason) { setError(errorText(reason, "实验结果加载失败")); } }
  async function exportManifest(item: ExperimentHistoryItem) { try { const manifest = await getReproducibilityManifest(item.run_id); const blob = new Blob([JSON.stringify(manifest, null, 2)], { type: "application/json;charset=utf-8" }); const link = document.createElement("a"); link.href = URL.createObjectURL(blob); link.download = `${item.run_id}_reproducibility_manifest.json`; link.click(); URL.revokeObjectURL(link.href); } catch (reason) { setError(errorText(reason, "复现清单导出失败")); } }
  async function createDraft(item: ExperimentHistoryItem) { try { const response = await createDraftFromHistory(item.run_id); const session = { ...createSetupSession(response.dataset, response.review), controlMode: response.preview.control_mode, fieldDecisions: response.preview.decisions, planPreview: response.preview, planId: response.preview.plan_id, planRevision: response.preview.revision, planStatus: response.preview.status, capabilityCheck: response.preview.capability_check, confirmationStatus: "ready" as const, currentStage: "settings" as const }; workflowStore.setDataset(response.dataset); workflowStore.setSetupSession(session); navigate("feature"); } catch (reason) { setError(errorText(reason, "历史方案无法创建草案")); } }
  async function runComparison() { if (selected.length === 2) try { setComparison(await compareExperiments(selected[0], selected[1])); } catch (reason) { setError(errorText(reason, "实验对比失败")); } }

  const pageCount = Math.max(1, Math.ceil(total / 20));
  return <div className="studio-page history-page">
    <header className="studio-page-header"><div><span className="studio-kicker">实验资产</span><h1>实验历史</h1><p>查询、比较和复用已保存的实验设计；历史方案只会生成可编辑草案，不会自动运行。</p></div><button className="secondary-button" type="button" onClick={() => void load()}><RefreshCw size={16}/>刷新</button></header>
    {error ? <div className="error-banner" role="alert">{error}</div> : null}
    <section className="studio-panel">
      <div className="studio-section-heading"><div><span className="studio-kicker">实验资产列表</span><h2>已保存实验</h2></div><span className="studio-status-pill">共 {total} 项</span></div>
      <form className="history-filter-bar" onSubmit={(event) => { event.preventDefault(); void load(1); }}><input aria-label="搜索实验" placeholder="搜索实验名称、数据集或运行编号" value={query} onChange={(event) => setQuery(event.target.value)}/><select aria-label="状态筛选" value={status} onChange={(event) => setStatus(event.target.value)}><option value="">全部状态</option><option value="completed">已完成</option><option value="failed">失败</option><option value="running">运行中</option></select><select aria-label="排序" value={sort} onChange={(event) => setSort(event.target.value)}><option value="created_desc">时间从新到旧</option><option value="created_asc">时间从旧到新</option></select><button className="primary-button" type="submit">查询</button></form>
      {loading ? <p className="studio-note">正在读取实验记录…</p> : items.length ? <div className="table-wrap studio-table-card"><table><thead><tr><th>对比</th><th>实验</th><th>数据集</th><th>状态</th><th>最佳结果</th><th>控制方式</th><th>方案</th><th>创建时间</th><th>操作</th></tr></thead><tbody>{items.map((item) => <tr key={item.run_id}>
        <td><input type="checkbox" aria-label={`选择 ${item.experiment_name} 进行对比`} disabled={item.status !== "completed"} checked={selected.includes(item.run_id)} onChange={() => toggle(item.run_id)}/></td>
        <td><strong>{item.experiment_name}</strong><small>{item.run_id}</small></td><td>{item.dataset_name || item.dataset_id || "未保存"}</td><td>{historyStatusLabel(item.status)}</td>
        <td>{item.best_model_display_name || item.best_model || "暂无"}<small>{item.metric ? `${metricLabel(item.metric)}: ${formatHistoryValue(item.best_score)}` : "尚无结果"}</small>{item.optimization_insight_count > 0 ? <span className="optimization-count">{item.optimization_insight_count} 条优化建议</span> : null}</td><td>{controlModeLabel(item.control_mode)}</td><td>{item.plan_revision ? `第 ${item.plan_revision} 版` : "历史实验"}</td><td>{new Date(item.created_time).toLocaleString("zh-CN", { hour12: false })}</td>
        <td><div className="history-actions"><button type="button" onClick={async () => { try { setDetail(await getExperimentHistoryDetail(item.run_id)); } catch (reason) { setError(errorText(reason, "详情加载失败")); } }}>查看详情</button>{item.status === "completed" ? <button type="button" onClick={() => void openResults(item.run_id)}>查看结果 <ArrowRight size={13}/></button> : null}<button type="button" title="下载 JSON 格式的实验复现事实" onClick={() => void exportManifest(item)}><Download size={13}/>下载复现清单</button>{item.plan_id ? <button type="button" title="复制为可编辑草案，不会自动运行" onClick={() => void createDraft(item)}><RotateCcw size={13}/>复制为新草案</button> : null}</div></td>
      </tr>)}</tbody></table></div> : <div className="empty-inline"><strong>没有符合条件的实验</strong><p>完成一次实验后，方案和结果会作为实验资产保存在这里。</p></div>}
      <div className="studio-actions split"><button className="primary-button" type="button" disabled={selected.length !== 2} onClick={() => void runComparison()}><GitCompareArrows size={16}/>对比已选实验（{selected.length}/2）</button><div className="pagination"><button type="button" disabled={page <= 1} onClick={() => void load(page - 1)}>上一页</button><span>{page} / {pageCount}</span><button type="button" disabled={page >= pageCount} onClick={() => void load(page + 1)}>下一页</button></div></div>
    </section>
    {detail ? <Timeline detail={detail}/> : null}{comparison ? <Comparison comparison={comparison}/> : null}
  </div>;
}

function Timeline({ detail }: { detail: ExperimentHistoryDetail }) { return <section className="studio-panel"><div className="studio-section-heading"><div><span className="studio-kicker">实验时间线</span><h2>实验详情</h2></div><History size={20}/></div><div className="experiment-timeline">{recordedTimeline(detail.timeline).map((item) => <div className={`timeline-event ${item.status}`} key={item.code}><span className="timeline-dot"/><div><strong>{item.label}</strong><p>{item.timeLabel}</p><small>{item.sourceLabel || "该阶段时间未保存"}</small></div></div>)}</div></section>; }
function Comparison({ comparison }: { comparison: ExperimentComparisonResponse }) { const result = comparison.result_comparison; return <section className="studio-panel comparison-panel"><div className="studio-section-heading"><div><span className="studio-kicker">实验历史规则</span><h2>实验对比</h2></div><span className="studio-status-pill">来源：实验历史</span></div><div className="comparison-head"><strong>{comparison.experiment_a.experiment_name}</strong><span>对比</span><strong>{comparison.experiment_b.experiment_name}</strong></div><h3>实验设计差异</h3><div className="table-wrap studio-table-card"><table><thead><tr><th>项目</th><th>实验 A</th><th>实验 B</th><th>变化</th></tr></thead><tbody>{comparisonRows(comparison).map((row) => <tr key={row.label} className={row.changed ? "comparison-changed" : ""}><td>{row.label}</td><td>{row.valueA}</td><td>{row.valueB}</td><td>{row.changed ? "已变化" : "一致"}</td></tr>)}</tbody></table></div><h3>结果差异</h3><div className="studio-metric-strip"><Metric label="实验 A 最佳模型" value={result.best_model_a || "未保存"}/><Metric label="实验 B 最佳模型" value={result.best_model_b || "未保存"}/><Metric label="实验 A 分数" value={formatHistoryValue(result.best_score_a)}/><Metric label="实验 B 分数" value={formatHistoryValue(result.best_score_b)}/><Metric label="分数差" value={result.directly_comparable ? formatHistoryValue(result.score_delta) : "验证口径不同，不可直接比较"}/></div><div className="history-insights"><h3>规则型总结</h3>{comparison.insights.map((item) => <article key={item.code}><p>{item.message}</p><small>来源：实验历史规则</small></article>)}</div></section>; }
function Metric({ label, value }: { label: string; value: string }) { return <div className="studio-metric"><span>{label}</span><strong>{value}</strong></div>; }
function errorText(error: unknown, fallback: string) { return error instanceof Error ? error.message : fallback; }
function metricLabel(value: string) { return ({ accuracy: "准确率", macro_f1: "宏平均 F1", f1: "F1", roc_auc: "ROC-AUC", pr_auc: "PR-AUC", rmse: "均方根误差", mae: "平均绝对误差", r2: "决定系数 R²" } as Record<string, string>)[value] ?? value; }
