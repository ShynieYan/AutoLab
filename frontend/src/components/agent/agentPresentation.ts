import type { AgentRound, AgentSessionDetail } from "../../types/p0";
import { modelLabel } from "../presentation/displayLabels.ts";

export const mutableFieldLabel: Record<string, string> = {
  models: "模型范围",
  search_space: "参数搜索空间",
  trial_allocation: "试验次数（Trial）分配",
  model_complexity: "模型复杂度",
};
export const lockedFieldLabel: Record<string, string> = {
  dataset: "数据集",
  target: "目标变量",
  group: "分组字段",
  metric: "评价指标",
  validation: "验证策略",
  features: "特征语义",
};
mutableFieldLabel.class_imbalance = "少数类与类别不平衡策略";

export function agentStatusLabel(status: string) {
  return (
    (
      {
        draft: "待定义目标",
        awaiting_authorization: "等待授权",
        authorized: "已授权，等待启动",
        authorized_waiting_start: "已授权，等待启动",
        initializing: "正在初始化",
        running: "优化中",
        paused: "已暂停",
        completed: "已完成",
        failed: "失败",
        cancelled: "已取消",
      } as Record<string, string>
    )[status] ?? "未知状态"
  );
}
export function agentViewState(
  status: string,
  roundCount = 0,
): "setup" | "waiting_start" | "running" | "result" {
  if (status === "authorized" || status === "authorized_waiting_start")
    return "waiting_start";
  if (status === "initializing" || status === "running") return "running";
  if (["completed", "failed", "cancelled"].includes(status) || roundCount > 0)
    return "result";
  return "setup";
}
export function stopReasonLabel(reason?: string | null) {
  return (
    (
      {
        goal_achieved: "实验目标已达到",
        budget_exhausted: "实验预算已耗尽",
        no_meaningful_improvement: "连续实验没有明显提升",
        no_valid_action: "没有剩余的合法优化动作",
        consecutive_failures: "连续执行失败",
        authorization_revoked: "用户撤销授权",
        user_cancelled: "用户取消",
      } as Record<string, string>
    )[reason || ""] ??
    reason ??
    "尚未停止"
  );
}
export function stopReasonDetail(
  reason: string | null | undefined,
  roundCount: number,
  evidence: string[] = [],
) {
  if (reason === "goal_achieved" && roundCount === 1)
    return "基线实验已达到性能目标，无需继续优化。";
  if (reason === "goal_achieved") return "已达到性能目标，自动优化停止。";
  if (reason === "no_meaningful_improvement")
    return "连续 2 轮无明显提升，自动优化停止。";
  if (reason === "no_valid_action") return "未发现可执行的下一轮优化动作。";
  if (reason === "budget_exhausted" && evidence.includes("limit=max_rounds"))
    return `已达到最多 ${roundCount} 轮限制，自动优化停止。`;
  if (reason === "budget_exhausted") return "预算不足，自动优化停止。";
  if (reason === "consecutive_failures")
    return "连续 2 轮执行失败，自动优化停止。";
  if (reason === "authorization_revoked")
    return "Agent 授权已撤销，自动优化停止。";
  return stopReasonLabel(reason);
}
export function agentActionLabel(action: string) {
  if (action === "allocate_model_trials") return "动态分配模型 Trial";
  if (action === "set_class_weight_policy") return "启用类别权重策略";
  if (action === "tune_decision_threshold") return "调整分类决策阈值";
  if (action === "class_imbalance_strategy_preview") return "类别不平衡策略 Preview";
  return (
    (
      {
        establish_baseline: "建立基线实验",
        remove_low_value_model: "淘汰低价值模型",
        expand_model_candidates: "增加候选模型",
        expand_search_space: "扩大搜索预算档位",
        narrow_search_space: "收窄搜索预算档位",
        expand_model_search_space: "扩大模型参数搜索范围",
        narrow_model_search_space: "收窄模型参数搜索范围",
        reduce_model_complexity: "降低模型复杂度",
        increase_model_complexity: "提高模型复杂度",
      } as Record<string, string>
    )[action] ?? "未识别的优化动作"
  );
}
export function roundEndReasonLabel(reason?: string | null) {
  return (
    (
      {
        candidate_promoted: "候选方案晋升",
        candidate_rejected: "保留当前最佳方案",
        run_failed: "本轮执行失败",
      } as Record<string, string>
    )[reason || ""] ??
    reason ??
    "进行中"
  );
}
export function riskLevelLabel(level: string) {
  return (
    (
      { low: "低风险", medium: "中等风险", high: "高风险" } as Record<
        string,
        string
      >
    )[level] ?? level
  );
}
export function permissionResultLabel(result?: unknown) {
  return (
    (
      {
        allowed: "已授权",
        denied: "未授权",
        prohibited: "禁止执行",
        authorization_required: "需要重新授权",
      } as Record<string, string>
    )[String(result)] ?? String(result ?? "未知")
  );
}
export function actorLabel(actor: string) {
  return (
    (
      {
        user: "用户",
        rule_agent: "规则型 Agent",
        system: "系统",
        compiler: "执行前检查",
        engine: "实验引擎",
      } as Record<string, string>
    )[actor] ?? "其他执行方"
  );
}
export function decisionReasonLabel(code?: string | null) {
  return (
    (
      {
        baseline_required: "需要先建立基线",
        improvement_available: "发现可提升的候选方案",
        no_meaningful_improvement: "没有观察到明显提升",
        candidate_promoted: "候选方案成为当前最佳",
        candidate_rejected: "候选方案未超过当前最佳",
        budget_exhausted: "优化预算已用完",
        permission_denied: "操作超出授权范围",
        action_completed: "优化动作已完成",
        LLM_NOT_CONFIGURED: "DeepSeek 未配置，已使用规则自动优化",
        LLM_UNAVAILABLE: "DeepSeek 不可用，已使用规则自动优化",
        LLM_CALL_FAILED: "DeepSeek 调用失败，已安全回退",
        LLM_TIMEOUT: "DeepSeek 调用超时，已安全回退",
        LLM_INVALID_JSON: "DeepSeek 返回格式异常，已安全回退",
        LLM_INVALID_SCHEMA: "DeepSeek Proposal 字段不符合协议",
        LLM_POLICY_REJECTED: "DeepSeek 建议未通过安全检查",
        LLM_NO_ADOPTABLE_DELTA: "DeepSeek 建议没有可采纳动作",
        LLM_NO_MATCHING_SAFE_CANDIDATE:
          "DeepSeek 建议未匹配规则安全候选动作",
        LLM_CONSERVATIVE_FALLBACK: "本轮采用规则自动优化",
      } as Record<string, string>
    )[code || ""] ?? "优化决策已记录"
  );
}
export function allowedActionsForFields(fields: string[]) {
  return [
    "establish_baseline",
    ...(fields.includes("models")
      ? ["remove_low_value_model", "expand_model_candidates"]
      : []),
    ...(fields.includes("search_space")
      ? [
          "expand_search_space",
          "narrow_search_space",
          "expand_model_search_space",
          "narrow_model_search_space",
        ]
      : []),
    ...(fields.includes("model_complexity")
      ? ["reduce_model_complexity", "increase_model_complexity"]
      : []),
    ...(fields.includes("trial_allocation") ? ["allocate_model_trials"] : []),
    ...(fields.includes("class_imbalance")
      ? ["set_class_weight_policy", "tune_decision_threshold", "class_imbalance_strategy_preview"]
      : []),
  ];
}
export function performanceSeries(detail: AgentSessionDetail | null) {
  return (detail?.rounds || [])
    .filter(
      (
        item,
      ): item is AgentRound & {
        candidate_ref: NonNullable<AgentRound["candidate_ref"]>;
      } => Boolean(item.candidate_ref),
    )
    .map((item) => ({
      round: item.round_number,
      score: item.candidate_ref.primary_score,
      model: modelLabel(item.candidate_ref.model_id),
      promoted: item.became_current_best,
    }));
}

export function agentElapsedSeconds(
  serverStartedAt?: string | null,
  serverEndedAt?: string | null,
  localStartedAtMs?: number | null,
  clockMs = Date.now(),
) {
  const serverStartMs = serverStartedAt
    ? Date.parse(serverStartedAt)
    : Number.NaN;
  const startedAtMs = Number.isFinite(serverStartMs)
    ? serverStartMs
    : localStartedAtMs;
  if (startedAtMs == null || !Number.isFinite(startedAtMs)) return 0;
  const serverEndMs = serverEndedAt ? Date.parse(serverEndedAt) : Number.NaN;
  const endedAtMs = Number.isFinite(serverEndMs) ? serverEndMs : clockMs;
  if (!Number.isFinite(endedAtMs)) return 0;
  return Math.max(0, Math.floor((endedAtMs - startedAtMs) / 1000));
}
