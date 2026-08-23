import type { ExperimentSourceSummary } from "../../types/p0";
import { controlModeLabel } from "../presentation/displayLabels.ts";

export function experimentControlModeLabel(mode: ExperimentSourceSummary["control_mode"]) {
  return controlModeLabel(mode);
}

export function experimentSourceRows(source: ExperimentSourceSummary) {
  return [
    { label: "任务类型", value: source.task_type },
    { label: "目标变量", value: source.target },
    { label: "分组字段", value: source.group || "不使用" },
    { label: "评价指标", value: source.metric },
    { label: "验证策略", value: source.validation },
    { label: "模型范围", value: source.models.join("、") },
    { label: "搜索预算", value: source.search_budget }
  ];
}

export function experimentDesignRationale(source: ExperimentSourceSummary | null) {
  if (!source) return [];
  return source.decisions.filter((item) => ["metric", "validation", "models"].includes(item.field));
}
