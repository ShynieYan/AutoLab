import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Database, Eye, FileUp, RefreshCw, X } from "lucide-react";

import { getFullDatasetPreview } from "../../api/client";
import type { DatasetSummary } from "../../types/p0";
import type { AIReview } from "../../types/setupV2";
import { FeedbackState } from "../feedback/FeedbackState";
import { reviewState, riskClass } from "./setupPresentation";
import { previewPageSize } from "./dataPreviewPresentation";

export function DataAnalysisPanel({
  dataset,
  review,
  loading,
  uploading,
  error,
  onFile,
  onRetry
}: {
  dataset: DatasetSummary | null;
  review: AIReview | null;
  loading: boolean;
  uploading: boolean;
  error: string | null;
  onFile: (file: File) => void;
  onRetry: () => void;
}) {
  const state = reviewState(review, loading, error);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewRows, setPreviewRows] = useState<Record<string, unknown>[]>([]);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);

  useEffect(() => {
    setPreviewOpen(false);
    setPreviewRows(dataset?.preview ?? []);
    setPreviewError(null);
  }, [dataset?.dataset_id]);

  async function openPreview() {
    if (!dataset) return;
    setPreviewOpen(true);
    setPreviewRows(dataset.preview);
    setPreviewLoading(true);
    setPreviewError(null);
    try {
      const full = await getFullDatasetPreview(dataset.dataset_id, dataset.source_path);
      setPreviewRows(full.data);
    } catch {
      if (!dataset.preview.length) setPreviewError("数据预览暂时无法加载，请稍后重试。");
    } finally {
      setPreviewLoading(false);
    }
  }
  return (
    <div className="setup-v2-stack">
      <section className="studio-panel setup-upload-panel">
        <div className="studio-section-heading">
          <div><span className="studio-kicker">数据集</span><h2>上传实验数据</h2></div>
          {dataset ? <span className="studio-status-pill"><CheckCircle2 size={14} /> 已读取</span> : null}
        </div>
        <label className="studio-upload setup-upload">
          <FileUp size={28} />
          <strong>{uploading ? "正在读取数据…" : "选择 CSV 或 XLSX 数据文件"}</strong>
          <span>上传完成后自动执行结构化数据分析，不会生成聊天式回答。</span>
          <input type="file" accept=".csv,.xlsx,.xls" disabled={uploading || loading} onChange={(event) => { const file = event.target.files?.[0]; if (file) onFile(file); }} />
        </label>
        {dataset ? <div className="dataset-file-line"><Database size={16} /><strong>{dataset.filename}</strong><span>{dataset.rows} 行 · {dataset.columns} 列</span><button className="text-button" type="button" onClick={() => void openPreview()}><Eye size={15}/>预览数据</button></div> : null}
      </section>

      <FeedbackState
        className={`studio-panel review-state-panel ${state.state}`}
        tone={state.state === "error" ? "danger" : state.state === "ready" ? "success" : state.state === "loading" ? "loading" : "info"}
        title={state.title}
        description={state.description}
        action={(state.state === "error" || state.state === "missing") && dataset ? <button className="secondary-button" type="button" onClick={onRetry}><RefreshCw size={15} />重新分析</button> : null}
      />

      {review ? (
        <>
          <section className="setup-fact-grid" aria-label="数据概况">
            <Fact label="样本数量" value={review.dataset_facts.sample_count.toLocaleString("zh-CN")} />
            <Fact label="特征数量" value={review.dataset_facts.feature_count} />
            <Fact label="缺失率" value={`${(review.dataset_facts.missing_rate * 100).toFixed(2)}%`} />
            <Fact label="任务类型" value={review.dataset_facts.task_type_label} />
          </section>
          <section className="studio-panel">
            <div className="studio-section-heading"><div><span className="studio-kicker">潜在风险</span><h2>实验前风险检查</h2></div><span className="source-note">规则引擎分析</span></div>
            {review.risks.length ? <div className="review-risk-grid">{review.risks.map((risk) => (
              <article key={risk.risk_code} className={`review-risk-card ${riskClass(risk.level)}`}>
                <div className="risk-title"><AlertTriangle size={18} /><div><span>{risk.level}</span><h3>{risk.title}</h3></div></div>
                <dl><div><dt>问题描述</dt><dd>{risk.description}</dd></div><div><dt>可能影响</dt><dd>{risk.impact}</dd></div><div><dt>建议处理方式</dt><dd>{risk.suggestion}</dd></div></dl>
              </article>
            ))}</div> : <div className="studio-alert success">当前规则未识别出需要特别提示的数据风险。</div>}
          </section>
        </>
      ) : null}
      {previewOpen && dataset ? <DatasetPreview title={dataset.filename} rows={previewRows} totalRows={dataset.rows} loading={previewLoading} error={previewError} onRetry={() => void openPreview()} onClose={() => setPreviewOpen(false)}/> : null}
    </div>
  );
}

function DatasetPreview({ title, rows, totalRows, loading, error, onRetry, onClose }: { title: string; rows: Record<string, unknown>[]; totalRows: number; loading: boolean; error: string | null; onRetry: () => void; onClose: () => void }) {
  const [page, setPage] = useState(1);
  const pageSize = previewPageSize(rows.length);
  const columns = rows.length ? Object.keys(rows[0]) : [];
  const pageCount = Math.max(1, Math.ceil(rows.length / pageSize));
  const safePage = Math.min(page, pageCount);
  const start = (safePage - 1) * pageSize;
  const visibleRows = rows.slice(start, start + pageSize);
  useEffect(() => {
    const close = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [onClose]);
  return <div className="dataset-preview-scrim" role="presentation"><section className="full-dataset-preview-page" role="dialog" aria-modal="true" aria-label="完整数据预览">
    <div className="preview-window-header"><div><strong>完整数据预览</strong><span>{title} · {totalRows} 行 · {columns.length} 列</span></div><div className="preview-window-controls"><button type="button" aria-label="关闭数据预览" onClick={onClose}><X size={18}/></button></div></div>
    {loading ? <div className="studio-note">正在加载预览…</div> : null}
    {error ? <FeedbackState tone="warning" compact title="预览未加载" description={error} action={<button className="secondary-button compact" type="button" onClick={onRetry}>重新加载</button>}/> : null}
    <div className="full-dataset-preview-body">{columns.length ? <div className="dataset-table-scroll tall"><table><thead><tr><th>行号</th>{columns.map((column) => <th key={column}>{column}</th>)}</tr></thead><tbody>{visibleRows.map((row, index) => <tr key={start + index}><td>{start + index + 1}</td>{columns.map((column) => <td key={column}>{formatCell(row[column])}</td>)}</tr>)}</tbody></table></div> : !loading && !error ? <div className="studio-alert">当前数据没有可预览的记录。</div> : null}</div>
    <footer className="dataset-preview-pagination"><span>第 {rows.length ? start + 1 : 0}–{Math.min(start + pageSize, rows.length)} 行，共 {rows.length} 行</span><div className="pagination"><button type="button" disabled={safePage <= 1} onClick={() => setPage(safePage - 1)}>上一页</button><label>第<input aria-label="跳转页码" type="number" min="1" max={pageCount} value={safePage} onChange={(event) => setPage(Math.min(pageCount, Math.max(1, Number(event.target.value))))}/>页 / {pageCount}</label><button type="button" disabled={safePage >= pageCount} onClick={() => setPage(safePage + 1)}>下一页</button></div></footer>
  </section></div>;
}

function formatCell(value: unknown) {
  if (value === null || value === undefined || value === "") return "—";
  return String(value);
}

function Fact({ label, value }: { label: string; value: string | number }) {
  return <div className="setup-fact"><span>{label}</span><strong>{value}</strong></div>;
}
