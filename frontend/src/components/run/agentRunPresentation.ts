import type {
  AgentAction,
  AgentRound,
  AgentSessionDetail,
  ExperimentRunStatus,
} from "../../types/p0";

export type AgentRunStageTone =
  | "pending"
  | "running"
  | "completed"
  | "partial"
  | "failed"
  | "skipped"
  | "ready";

export type AgentRunStagePresentation = {
  name:
    | "数据准备"
    | "特征处理"
    | "模型训练"
    | "结果评估"
    | "自动优化"
    | "交付准备";
  status:
    | "待执行"
    | "进行中"
    | "已完成"
    | "部分完成"
    | "执行失败"
    | "已跳过"
    | "已就绪";
  result: string;
  tone: AgentRunStageTone;
};

const terminalStatuses = new Set(["completed", "failed", "cancelled"]);

export function agentRunHeadline(status: string, hasCandidate: boolean): string {
  if (status === "completed")
    return hasCandidate
      ? "运行完成，已保留本次搜索中的最优候选"
      : "运行结束，未产生可用候选";
  if (status === "failed") return "实验运行失败";
  if (status === "cancelled") return "实验运行已取消";
  if (status === "paused") return "实验运行已暂停";
  if (status === "authorized" || status === "authorized_waiting_start")
    return "已完成运行授权，等待自动启动";
  if (status === "initializing") return "正在启动自动优化";
  if (status === "running") return "自动优化正在执行";
  if (status === "draft" || status === "awaiting_authorization")
    return "自动优化尚未启动";
  return "运行状态待确认";
}

export function objectiveStatePresentation(
  hasTarget: boolean,
  reached: boolean,
  status: string,
): { label: "目标状态" | "优化状态"; value: string } {
  if (hasTarget) {
    if (status === "completed")
      return { label: "目标状态", value: reached ? "已达到目标阈值" : "未达到目标阈值" };
    if (status === "failed") return { label: "目标状态", value: "运行失败，未完成判断" };
    if (status === "cancelled") return { label: "目标状态", value: "运行取消，未完成判断" };
    return { label: "目标状态", value: reached ? "已达到目标阈值" : "尚未达到目标阈值" };
  }
  if (status === "completed") return { label: "优化状态", value: "模型搜索已完成" };
  if (status === "failed") return { label: "优化状态", value: "模型搜索未完成" };
  if (status === "cancelled") return { label: "优化状态", value: "模型搜索已取消" };
  if (status === "paused") return { label: "优化状态", value: "模型搜索已暂停" };
  if (status === "running" || status === "initializing")
    return { label: "优化状态", value: "正在搜索候选模型" };
  return { label: "优化状态", value: "等待模型搜索" };
}

export function metricChangePresentation(
  round: AgentRound,
  minimumPrimaryDelta?: number,
): string {
  if (round.round_number === 1) return "建立基线";
  const comparison = round.comparison_result;
  if (!comparison?.comparable || comparison.primary_delta == null)
    return "无可比较结果";
  const delta = comparison.primary_delta;
  if (Math.abs(delta) < 0.00005) return "无有效变化";
  if (delta < 0) return `下降 ${Math.abs(delta).toFixed(4)}`;
  const improvement = `改善 ${delta.toFixed(4)}`;
  if (
    minimumPrimaryDelta != null &&
    minimumPrimaryDelta > 0 &&
    delta < minimumPrimaryDelta
  )
    return `${improvement}，未达到 ${minimumPrimaryDelta.toFixed(4)} 的最小有效提升`;
  return improvement;
}

export function roundDecisionPresentation(round: AgentRound): string {
  if (round.became_current_best)
    return round.round_number === 1
      ? "设为当前最优候选"
      : "晋升为当前最优候选";
  if (round.candidate_ref) return "保留当前最优候选";
  return "未产生可晋升候选";
}

export function decisionSourcePresentation(
  round: AgentRound,
  action?: AgentAction,
): string {
  const source = round.llm_guidance?.final_decision_source;
  if (source === "llm_guided") return "DeepSeek 辅助动作";
  if (source === "rule_fallback") return "规则自动优化（DeepSeek 建议未采用）";
  if (source === "rule_based") return "规则自动优化";
  if (action?.source === "llm_guided") return "DeepSeek 辅助动作";
  if (action?.source === "rule_based") return "规则自动优化";
  return round.round_number === 1 ? "已确认实验方案" : "规则自动优化";
}

function stage(
  name: AgentRunStagePresentation["name"],
  status: AgentRunStagePresentation["status"],
  result: string,
  tone: AgentRunStageTone,
): AgentRunStagePresentation {
  return { name, status, result, tone };
}

export function buildAgentRunStages(
  detail: AgentSessionDetail,
  roundRuns: Record<string, ExperimentRunStatus>,
  running: boolean,
): AgentRunStagePresentation[] {
  const { session } = detail;
  const terminal = terminalStatuses.has(session.status);
  const hasRound = detail.rounds.length > 0;
  const hasRun = detail.rounds.some((item) => Boolean(item.run_id));
  const hasEvaluation = detail.rounds.some((item) => Boolean(item.candidate_ref));
  const latestRun = [...detail.rounds]
    .reverse()
    .map((round) => roundRuns[round.round_id])
    .find(Boolean);
  const successfulModels = latestRun?.completed_models.length ?? 0;
  const failedModels = latestRun?.failed_models.length ?? 0;

  const trainingStage = (() => {
    if (failedModels > 0 && successfulModels > 0)
      return stage(
        "模型训练",
        "部分完成",
        `${successfulModels} 个候选训练成功，${failedModels} 个训练失败`,
        "partial",
      );
    if (terminal && hasRun && !hasEvaluation)
      return stage("模型训练", "执行失败", "未产生可评估的候选结果", "failed");
    if (hasEvaluation)
      return stage(
        "模型训练",
        "已完成",
        successfulModels > 0
          ? `完成 ${successfulModels} 个候选模型训练`
          : "候选模型训练已结束",
        "completed",
      );
    if (hasRun && running)
      return stage("模型训练", "进行中", "正在训练候选模型", "running");
    return stage("模型训练", "待执行", "等待候选模型训练", "pending");
  })();

  const optimizationStage = (() => {
    if (session.status === "completed")
      return stage(
        "自动优化",
        "已完成",
        detail.rounds.length > 1
          ? `已完成 ${detail.rounds.length} 轮优化`
          : "基线完成后结束",
        "completed",
      );
    if (session.status === "failed")
      return stage("自动优化", "执行失败", "优化过程未正常完成", "failed");
    if (session.status === "cancelled")
      return stage(
        "自动优化",
        hasRound ? "部分完成" : "已跳过",
        hasRound ? `运行取消前已执行 ${detail.rounds.length} 轮` : "运行已取消",
        hasRound ? "partial" : "skipped",
      );
    if (hasEvaluation && running)
      return stage("自动优化", "进行中", "正在基于评估证据继续优化", "running");
    return stage("自动优化", "待执行", "等待评估结果", "pending");
  })();

  return [
    hasRound
      ? stage("数据准备", "已完成", "数据加载与训练输入准备完成", "completed")
      : stage(
          "数据准备",
          running ? "进行中" : "待执行",
          running ? "正在准备训练数据" : "等待运行启动",
          running ? "running" : "pending",
        ),
    hasRun
      ? stage("特征处理", "已完成", "已执行确认的特征方案", "completed")
      : stage(
          "特征处理",
          hasRound && running ? "进行中" : "待执行",
          hasRound && running ? "正在执行确认的特征方案" : "等待数据准备",
          hasRound && running ? "running" : "pending",
        ),
    trainingStage,
    hasEvaluation
      ? stage("结果评估", "已完成", "已生成可用评估指标", "completed")
      : stage(
          "结果评估",
          terminal && hasRun ? "执行失败" : hasRun && running ? "进行中" : "待执行",
          terminal && hasRun
            ? "未生成可用评估结果"
            : hasRun && running
              ? "正在评估候选结果"
              : "等待模型训练",
          terminal && hasRun ? "failed" : hasRun && running ? "running" : "pending",
        ),
    optimizationStage,
    terminal && session.current_best_ref
      ? stage("交付准备", "已就绪", "当前最优候选已就绪", "ready")
      : terminal
        ? stage("交付准备", "已跳过", "未产生可用候选", "skipped")
        : stage("交付准备", "待执行", "等待自动优化结束", "pending"),
  ];
}
