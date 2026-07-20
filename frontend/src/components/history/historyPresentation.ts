import type { ExperimentComparisonResponse, ExperimentHistoryItem, ExperimentTimelineItem } from "../../types/p0";
import { provenanceSourceLabel, runStatusLabel } from "../presentation/displayLabels.ts";

export function historyStatusLabel(status: string) {
  return runStatusLabel(status);
}
export function controlModeLabel(mode: ExperimentHistoryItem["control_mode"]) {
  if (mode === "ai_auto") return "AI自动设计";
  if (mode === "hybrid") return "AI辅助设计";
  if (mode === "expert") return "专家配置";
  return "历史模式未记录";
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
  return comparison.design_comparison.map((item) => ({ label: item.label, valueA: formatHistoryValue(item.experiment_a), valueB: formatHistoryValue(item.experiment_b), changed: item.changed, source: item.source }));
}
