import type { AlgorithmReportManifest } from "../../types/p0";

export function ReportOverview({ report }: { report: AlgorithmReportManifest }) {
  const sections = report.content_sections;
  const rows = sections?.leaderboard?.rows ?? [];
  const evaluation = sections?.best_model_evaluation;
  const evidence = sections?.evidence_completeness;
  const structured = sections?.basic?.schema_version === "2.0";
  if (!structured) return <section className="report-overview legacy-report"><div className="studio-alert warning">这是旧版报告，页面没有可展示的结构化摘要；仍可下载原文件查看。</div><ReportDownload report={report} /></section>;
  const coverage = evaluation?.prediction_coverage;
  const coverageLabel = coverage?.predicted_count != null && coverage.original_count != null ? `${coverage.predicted_count} / ${coverage.original_count}` : "记录不可用";
  return <section className="report-overview" aria-label="结构化实验报告摘要">
    <div className="report-overview-summary"><div><span>报告状态</span><strong>结构化 HTML 已生成</strong></div><div><span>模型数量</span><strong>{rows.length}</strong></div><div><span>最佳模型评估</span><strong>{evaluation?.status === "recorded" ? "已记录" : "记录不可用"}</strong></div><div><span>预测覆盖</span><strong>{coverageLabel}</strong></div><div><span>证据状态</span><strong>{evidenceStatusLabel(evidence?.overall_status)}</strong></div><div><span>限制说明</span><strong>{report.limitations.length} 项</strong></div></div>
    <div className="report-ranking-preview"><h3>模型性能与训练耗时</h3>{rows.length ? <div className="table-wrap"><table><thead><tr><th>排名</th><th>模型</th><th>主指标</th><th>分数</th><th>训练耗时</th></tr></thead><tbody>{rows.map((row, index) => <tr key={`${row.model_id ?? "model"}-${index}`}><td>{row.rank ?? index + 1}</td><td><strong title={row.model_name ?? row.model_id}>{row.model_name ?? row.model_id ?? "记录不可用"}</strong>{row.is_best ? <small>最佳模型</small> : null}</td><td>{row.metric ?? "记录不可用"}</td><td className="numeric-cell">{numberLabel(row.score)}</td><td className="numeric-cell">{row.fit_time_sec == null ? "记录不可用" : `${numberLabel(row.fit_time_sec)} 秒`}</td></tr>)}</tbody></table></div> : <p className="studio-note">本次报告没有可展示的模型排行榜记录。</p>}</div>
    <p className="studio-note">训练耗时来自本次模型训练记录，不代表端到端运行耗时或目标设备性能。</p>
    <ReportDownload report={report} />
  </section>;
}

function ReportDownload({ report }: { report: AlgorithmReportManifest }) {
  return <div className="studio-actions report-download-action"><a className="secondary-button" href={`/api/reports/${encodeURIComponent(report.report_id)}/download`}>下载 {report.report_format === "html" ? "HTML 实验报告" : report.report_format === "markdown" ? "历史 Markdown 报告" : "历史 JSON 报告"}</a></div>;
}

function numberLabel(value?: number | null) { return typeof value === "number" && Number.isFinite(value) ? value.toFixed(4) : "记录不可用"; }
function evidenceStatusLabel(value?: string) { return ({ complete: "完整", recorded: "已记录", partial: "部分缺失", evidence_insufficient: "证据不足" } as Record<string, string>)[value ?? ""] ?? "记录不可用"; }
