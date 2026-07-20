import type { OptimizationInsight } from "../../types/p0";

export function optimizationSourceLabel(source: OptimizationInsight["source"]) {
  return source === "Experiment History Rule" ? "实验历史规则" : "评估规则";
}

export function optimizationAdvisorState(insights: OptimizationInsight[], loading: boolean, error: string | null) {
  if (loading) return "loading" as const;
  if (error) return "error" as const;
  return insights.length ? "ready" as const : "empty" as const;
}
