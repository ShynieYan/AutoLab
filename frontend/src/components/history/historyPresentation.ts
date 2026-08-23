import type { ExperimentComparisonResponse, ExperimentHistoryItem, ExperimentTimelineItem } from "../../types/p0";
import { controlModeLabel as sharedControlModeLabel, provenanceSourceLabel, runStatusLabel } from "../presentation/displayLabels.ts";

export function historyStatusLabel(status: string) {
  return runStatusLabel(status);
}
export function controlModeLabel(mode: ExperimentHistoryItem["control_mode"]) {
  return sharedControlModeLabel(mode);
}
export function formatHistoryValue(value: unknown): string {
  if (value == null || value === "") return "未记录";
  if (Array.isArray(value)) return value.length ? value.join("、") : "未记录";
  if (typeof value === "number") return Number.isInteger(value) ? String(value) : value.toFixed(4);
  return String(value);
}
export function recordedTimeline(events: ExperimentTimelineItem[]) {
  return events.map((event) => ({ ...event, sourceLabel: event.source ? provenanceSourceLabel(event.source) : null, timeLabel: event.occurred_at ? new Date(event.occurred_at).toLocaleString("zh-CN", { hour12: false }) : "暂无真实记录" }));
}
export function comparisonRows(comparison: ExperimentComparisonResponse | null) {
  if (!comparison) return [];
  return comparison.design_comparison.map((item) => ({
    label: item.label,
    valueA: item.field === "control_mode" ? sharedControlModeLabel(String(item.experiment_a ?? "")) : formatHistoryValue(item.experiment_a),
    valueB: item.field === "control_mode" ? sharedControlModeLabel(String(item.experiment_b ?? "")) : formatHistoryValue(item.experiment_b),
    changed: item.changed,
    source: provenanceSourceLabel(item.source),
  }));
}

const comparisonCheckLabels: Record<string, string> = {
  task: "任务类型",
  dataset_hash: "数据内容",
  target: "目标变量",
  feature_schema: "特征及顺序",
  metric: "评价指标",
  metric_direction: "指标优化方向",
  validation: "验证策略",
  split: "数据划分",
  evaluation: "扩展评估证据",
};

export function comparisonPresentation(comparison: ExperimentComparisonResponse) {
  const status = comparison.comparability?.status
    ?? (comparison.result_comparison.directly_comparable ? "comparable" : "not_comparable");
  const content = {
    comparable: { label: "可以直接比较", summary: "关键实验口径与评估证据一致，可以查看主指标差值。", tone: "success" },
    not_comparable: { label: "不可直接比较", summary: "关键实验口径存在差异，分数只能分别查看，不能据此判断优劣。", tone: "warning" },
    evidence_insufficient: { label: "比较证据不足", summary: "部分历史证据缺失，暂时不能确认两个结果是否可直接比较。", tone: "neutral" },
  } as const;
  return { status, ...content[status] };
}

export function comparisonCheckRows(comparison: ExperimentComparisonResponse) {
  return Object.entries(comparison.comparability?.checks ?? {}).map(([key, matched]) => ({
    key,
    label: comparisonCheckLabels[key] ?? "其他检查",
    matched,
    result: matched ? "一致" : "不一致或缺失",
  }));
}

export function comparisonScore(value: number | null) {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(4) : "未记录";
}

export function comparisonDelta(comparison: ExperimentComparisonResponse) {
  const value = comparison.result_comparison.score_delta;
  if (!comparison.result_comparison.directly_comparable || typeof value !== "number" || !Number.isFinite(value)) return "不可直接比较";
  return `${value > 0 ? "+" : ""}${value.toFixed(4)}`;
}
