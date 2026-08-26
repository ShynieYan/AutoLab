import type { AIReview, ControlMode, DecisionField, FieldDecision, PlanPreviewV2, ReviewRisk } from "../../types/setupV2";
import { controlModeLabel, provenanceSourceLabel } from "../presentation/displayLabels.ts";

export const controlModeOptions: Array<{ value: ControlMode; title: string; description: string }> = [
  { value: "ai_auto", title: controlModeLabel("ai_auto"), description: "根据数据特点自动提出实验方案，用户只确认数据语义和必要约束。" },
  { value: "hybrid", title: controlModeLabel("hybrid"), description: "用户指定关键参数，其余字段由规则引擎完成设计。" },
  { value: "expert", title: controlModeLabel("expert"), description: "用户完全控制关键实验参数，缺少配置时不自动补齐。" }
];

export const controlModeGuidance: Record<ControlMode, { title: string; description: string }> = {
  ai_auto: { title: "你确认数据语义，AutoLab 完成方案设计", description: "目标变量、分组字段和特征语义由你确认；评价指标、验证策略、模型范围和搜索预算由系统推荐。" },
  hybrid: { title: "你锁定关键参数，AutoLab 补全其余设置", description: "你明确选择的参数会被锁定；未指定的参数由系统推荐，并在详细方案中说明依据。" },
  expert: { title: "关键实验参数全部由你决定", description: "评价指标、验证策略、模型范围和搜索预算必须完整设置，系统不会自动补齐。" }
};

export function sourceLabel(source: FieldDecision["source"]): string {
  return provenanceSourceLabel(source);
}

export function sourceClass(source: FieldDecision["source"]): string {
  return { user: "user", planner: "planner", default: "default" }[source];
}

export function riskClass(level: ReviewRisk["level"]): string {
  return level === "严重" ? "critical" : level === "警告" ? "warning" : "info";
}

export function reviewState(review: AIReview | null, loading: boolean, error: string | null) {
  if (loading) return { state: "loading" as const, title: "正在分析数据", description: "规则引擎正在识别任务类型、数据风险和实验约束。" };
  if (error) return { state: "error" as const, title: "数据分析未完成", description: error };
  if (!review) return { state: "missing" as const, title: "尚未生成数据分析", description: "需要先完成数据分析，才能进入实验设置。" };
  return { state: "ready" as const, title: "数据分析已完成", description: "请审阅分析结果并确认数据定义。" };
}

export const decisionOrder: DecisionField[] = ["target", "group", "positive_class", "features", "metric", "validation", "models", "search_budget", "resource_constraints"];

export const decisionLabels: Record<DecisionField, string> = {
  target: "目标变量",
  task_type: "任务类型",
  group: "分组字段",
  positive_class: "正类",
  features: "特征范围",
  metric: "评价指标",
  validation: "验证策略",
  models: "模型范围",
  search_budget: "搜索预算",
  resource_constraints: "资源限制"
};

export function proposalRows(preview: PlanPreviewV2 | null) {
  if (!preview) return [];
  return decisionOrder.map((field) => ({ field, label: decisionLabels[field], decision: preview.decisions[field] }));
}

export function displayDecision(decision: FieldDecision): string {
  if (decision.display_value) return decision.display_value;
  if (Array.isArray(decision.value)) return decision.value.join("、") || "未设置";
  if (decision.value === null || decision.value === undefined || decision.value === "") return "未设置";
  return String(decision.value);
}
