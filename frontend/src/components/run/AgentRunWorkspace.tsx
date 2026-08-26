import {
  AlertTriangle,
  ArrowRight,
  Bot,
  FileText,
  RefreshCcw,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import type { PageKey } from "../../app/App";
import {
  getAgentSession,
  getRunStatus,
  getRunSummary,
  runAgentRound,
  runAgentSession,
} from "../../api/client";
import { workflowStore } from "../../stores/workflowStore";
import type { AgentSessionDetail, ExperimentRunStatus } from "../../types/p0";
import { FeedbackState } from "../feedback/FeedbackState";
import {
  actorLabel,
  agentElapsedSeconds,
  agentActionLabel,
  agentStatusLabel,
  decisionReasonLabel,
  roundEndReasonLabel,
  stopReasonDetail,
} from "../agent/agentPresentation";
import {
  metricLabel,
  modelLabel,
  runStageLabel,
} from "../presentation/displayLabels";
import { executionStatusFromAgentSession } from "../setup/experimentLaunchState";
import { StepPills } from "../StepPills";
import {
  failedModelCountLabel,
  successfulModelCountLabel,
} from "./runDisplayState";
import {
  agentRunHeadline,
  buildAgentRunStages,
  decisionSourcePresentation,
  metricChangePresentation,
  objectiveStatePresentation,
  roundDecisionPresentation,
} from "./agentRunPresentation";

const storageKey = "autolab.agent.session_id";
const terminalStatuses = ["completed", "failed", "cancelled"];

const guidanceReasonLabels: Record<string, string> = {
  llm_not_configured: "LLM 未配置",
  llm_unavailable: "LLM 当前不可用",
  llm_call_failed: "DeepSeek 调用失败",
  llm_timeout: "DeepSeek 调用超时",
  llm_invalid_json: "DeepSeek 返回格式异常，系统已安全回退",
  llm_invalid_schema: "DeepSeek Proposal 字段不符合协议，系统已安全回退",
  policy_rejected: "DeepSeek 建议未通过安全检查",
  no_adoptable_delta: "DeepSeek 建议中没有可被 Agent 采纳的动作",
  no_matching_safe_candidate: "DeepSeek 建议未匹配本轮规则安全候选动作",
  validator_rejected: "Validator 未通过",
  compiler_rejected: "Compiler 未通过",
  budget_rejected: "预算检查未通过",
  conservative_rule_fallback: "系统已回退规则自动优化，并按保守策略继续本轮",
  evidence_insufficient: "当前没有足够的历史评估证据",
};

function guidanceReason(value: string | null): string {
  return value ? guidanceReasonLabels[value] ?? value : "无";
}

function finalDecisionLabel(value: "rule_based" | "llm_guided" | "rule_fallback"): string {
  if (value === "llm_guided") return "DeepSeek 辅助动作";
  if (value === "rule_fallback") return "规则自动优化动作";
  return "规则自动优化动作";
}

function lineageEventPresentation(
  event: AgentSessionDetail["lineage"][number],
  rounds: AgentSessionDetail["rounds"],
): { title: string; reason: string } {
  if (event.event_type !== "llm_guidance_fallback") {
    return {
      title: decisionReasonLabel(event.reason_code),
      reason: event.reason,
    };
  }
  const round = rounds.find((item) => item.round_id === event.round_id);
  const reason =
    round?.llm_guidance?.not_adopted_reason ??
    round?.llm_guidance?.fallback_reason ??
    null;
  if (reason === "llm_invalid_json") {
    return {
      title: "DeepSeek 返回格式异常，已安全回退",
      reason:
        "DeepSeek 返回格式异常，未生成可采纳的结构化建议；系统已安全回退，并采用规则自动优化。",
    };
  }
  if (reason === "llm_invalid_schema") {
    return {
      title: "DeepSeek Proposal 字段不符合协议",
      reason:
        "DeepSeek 已返回 JSON，但 Proposal 字段不符合协议；系统已安全回退，并采用规则自动优化。",
    };
  }
  if (reason === "no_matching_safe_candidate") {
    return {
      title: "DeepSeek 建议未匹配规则安全候选动作",
      reason:
        "DeepSeek 已生成建议并通过安全检查，但未匹配本轮规则安全候选动作；本轮已使用规则自动优化。",
    };
  }
  if (reason === "no_adoptable_delta") {
    return {
      title: "DeepSeek 建议没有可采纳动作",
      reason:
        "DeepSeek 已生成建议并通过安全检查，但建议中没有可被 Agent 采纳的动作；本轮已使用规则自动优化。",
    };
  }
  return {
    title: decisionReasonLabel(event.reason_code),
    reason: event.reason,
  };
}

export function AgentRunWorkspace({
  navigate,
  sessionId,
  historicalRunId = null,
  readOnly = false,
}: {
  navigate: (page: PageKey) => void;
  sessionId?: string | null;
  historicalRunId?: string | null;
  readOnly?: boolean;
}) {
  const [detail, setDetail] = useState<AgentSessionDetail | null>(null);
  const [roundRuns, setRoundRuns] = useState<
    Record<string, ExperimentRunStatus>
  >({});
  const [selectedRoundId, setSelectedRoundId] = useState<string | null>(null);
  const [expandedRoundIds, setExpandedRoundIds] = useState<Set<string>>(
    () => new Set(),
  );
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [logError, setLogError] = useState<string | null>(null);
  const [clock, setClock] = useState(Date.now());
  const autoStarted = useRef(false);
  const localExecutionStartedAt = useRef<number | null>(null);

  useEffect(() => {
    const resolvedSessionId = sessionId ?? localStorage.getItem(storageKey);
    if (!resolvedSessionId) {
      setError("未找到自主优化会话，请返回详细方案重新确认运行方式。");
      setLoading(false);
      return;
    }
    void getAgentSession(resolvedSessionId)
      .then(setDetail)
      .catch(() => setError("自主优化状态暂时无法读取，请稍后重试。"))
      .finally(() => setLoading(false));
  }, [sessionId]);

  useEffect(() => {
    if (!detail || readOnly) return;
    const setupSession = workflowStore.getSnapshot().setupSession;
    if (
      !setupSession ||
      setupSession.confirmedPlanId !== detail.session.confirmed_plan_id
    )
      return;
    const executionStatus = executionStatusFromAgentSession(
      detail.session.status,
    );
    const planStatus =
      executionStatus === "completed"
        ? "completed"
        : executionStatus === "failed"
          ? "failed"
          : "running";
    const runId =
      detail.session.current_best_ref?.run_id ??
      [...detail.rounds].reverse().find((round) => round.run_id)?.run_id ??
      setupSession.runId;
    workflowStore.updateSetupSession({
      executionStatus,
      planStatus,
      runId,
      confirmedPlan: setupSession.confirmedPlan
        ? { ...setupSession.confirmedPlan, status: planStatus }
        : null,
    });
  }, [detail?.session.session_version, detail?.session.status, readOnly]);

  useEffect(() => {
    if (
      readOnly ||
      !detail ||
      terminalStatuses.includes(detail.session.status) ||
      autoStarted.current
    )
      return;
    autoStarted.current = true;
    void executeAutomatically(detail);
  }, [detail?.session.session_id, readOnly]);

  useEffect(() => {
    if (!detail || terminalStatuses.includes(detail.session.status)) return;
    const timer = window.setInterval(() => setClock(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [detail?.session.status]);

  useEffect(() => {
    const completedRounds = (detail?.rounds ?? []).filter(
      (round) => round.run_id,
    );
    if (!completedRounds.length) return;
    let active = true;
    setLogError(null);
    void Promise.allSettled(
      completedRounds.map(
        async (round) =>
          [round.round_id, await getRunStatus(round.run_id!)] as const,
      ),
    ).then((results) => {
      if (!active) return;
      const loaded: Record<string, ExperimentRunStatus> = {};
      for (const result of results)
        if (result.status === "fulfilled")
          loaded[result.value[0]] = result.value[1];
      setRoundRuns((current) => ({ ...current, ...loaded }));
      if (results.some((result) => result.status === "rejected"))
        setLogError("部分轮次日志暂时无法读取，可刷新页面后重试。");
      setSelectedRoundId(
        (current) =>
          current ?? completedRounds[completedRounds.length - 1].round_id,
      );
    });
    return () => {
      active = false;
    };
  }, [detail?.rounds]);

  const latestRoundId = detail?.rounds.length
    ? detail.rounds[detail.rounds.length - 1].round_id
    : undefined;
  useEffect(() => {
    if (!latestRoundId) return;
    setExpandedRoundIds((current) => {
      if (current.has(latestRoundId)) return current;
      return new Set([latestRoundId]);
    });
  }, [latestRoundId]);

  async function publishBest(latest: AgentSessionDetail) {
    const runId = latest.session.current_best_ref?.run_id;
    if (!runId) return;
    const [status, summary] = await Promise.all([
      getRunStatus(runId),
      getRunSummary(runId),
    ]);
    workflowStore.setRunStatus(status);
    workflowStore.setSummary(summary);
    workflowStore.updateSetupSession({
      runId,
      executionStatus:
        latest.session.status === "completed" ? "completed" : "failed",
      planStatus:
        latest.session.status === "completed" ? "completed" : "failed",
    });
  }

  async function finishRecoverableSession(latest: AgentSessionDetail) {
    const recovered = await runAgentSession(latest.session.session_id);
    setDetail(recovered);
    setError(null);
    await publishBest(recovered);
  }

  async function executeAutomatically(initial: AgentSessionDetail) {
    if (running) return;
    if (localExecutionStartedAt.current === null)
      localExecutionStartedAt.current = Date.now();
    setRunning(true);
    setError(null);
    let latest = initial;
    try {
      latest = await getAgentSession(initial.session.session_id);
      setDetail(latest);
      if (terminalStatuses.includes(latest.session.status)) {
        await publishBest(latest);
        return;
      }
      const limit = latest.session.authorization.budget_grant.max_rounds;
      while (
        latest.session.budget_consumption.rounds_used < limit &&
        !terminalStatuses.includes(latest.session.status)
      ) {
        latest = await runAgentRound(latest.session.session_id);
        setDetail(latest);
      }
      await finishRecoverableSession(latest);
    } catch (reason) {
      const message =
        reason instanceof Error ? reason.message : "自主优化执行未完成。";
      if (
        message.includes("NO_VALID_ACTION") ||
        message.includes("DUPLICATE_ACTION")
      ) {
        try {
          await finishRecoverableSession(latest);
          return;
        } catch {
          /* 使用下方统一错误恢复 */
        }
      }
      try {
        const refreshed = await getAgentSession(latest.session.session_id);
        setDetail(refreshed);
        if (terminalStatuses.includes(refreshed.session.status)) {
          setError(null);
          await publishBest(refreshed);
          return;
        }
      } catch {
        /* 保留最后一次可见进度 */
      }
      setError(
        message.includes("DUPLICATE_ACTION")
          ? "检测到历史优化动作冲突，系统没有重复执行该动作，但会话状态暂时无法自动收敛。请重新同步状态。"
          : message,
      );
    } finally {
      setRunning(false);
    }
  }

  function retry() {
    if (!detail || running) return;
    void executeAutomatically(detail);
  }

  if (loading)
    return (
      <section className="studio-page core-console-page">
        <StepPills current="run" navigate={navigate} historicalRunId={historicalRunId} />
        <FeedbackState tone="loading" title="正在加载自主优化状态" description="正在恢复 Agent 会话、轮次与预算使用情况。" />
      </section>
    );
  if (!detail)
    return (
      <section className="studio-page core-console-page">
        <StepPills current="run" navigate={navigate} historicalRunId={historicalRunId} />
        <div className="studio-alert danger" role="alert">
          {error}
        </div>
        <button className="secondary-button" onClick={() => navigate(readOnly ? "history" : "plan")}>
          {readOnly ? "返回实验中心" : "返回详细方案"}
        </button>
      </section>
    );

  const session = detail.session;
  const terminal = terminalStatuses.includes(session.status);
  const failed = session.status === "failed";
  const cancelled = session.status === "cancelled";
  const waiting = ["authorized", "authorized_waiting_start"].includes(
    session.status,
  );
  const best = session.current_best_ref;
  const primaryObjective =
    session.goal.objectives.find(
      (objective) => objective.priority === "primary",
    ) ?? session.goal.objectives[0];
  const targetObjective =
    session.goal.objectives.find(
      (objective) =>
        objective.target_value != null &&
        objective.metric === primaryObjective?.metric,
    );
  const latestRound = detail.rounds.length
    ? detail.rounds[detail.rounds.length - 1]
    : null;
  const selectedRound =
    detail.rounds.find((round) => round.round_id === selectedRoundId) ??
    latestRound;
  const selectedRun = selectedRound
    ? roundRuns[selectedRound.round_id]
    : undefined;
  const selectedAction = selectedRound
    ? detail.actions.find(
        (action) => action.round_id === selectedRound.round_id,
      )
    : undefined;
  const elapsedSeconds = agentElapsedSeconds(
    session.started_at,
    session.ended_at,
    localExecutionStartedAt.current,
    clock,
  );
  const activeRound = terminal
    ? session.budget_consumption.rounds_used
    : Math.min(
        session.budget_consumption.rounds_used + 1,
        session.authorization.budget_grant.max_rounds,
      );
  const targetReached = Boolean(
    best && objectiveReached(targetObjective, best.primary_score),
  );
  const objectiveState = objectiveStatePresentation(
    targetObjective?.target_value != null,
    targetReached,
    session.status,
  );
  const overviewHeadline = agentRunHeadline(session.status, Boolean(best));
  const stopDetail = stopReasonDetail(
    session.stop_resolution?.primary_reason,
    detail.rounds.filter((round) => Boolean(round.run_id)).length,
    session.stop_resolution?.evidence ?? [],
  );
  const processSteps = buildAgentRunStages(detail, roundRuns, running);
  return (
    <section className="studio-page agent-run-workspace core-console-page">
      <StepPills current="run" navigate={navigate} historicalRunId={historicalRunId ?? best?.run_id ?? latestRound?.run_id ?? null} />
      <header className="studio-page-header">
        <span className="studio-kicker">自动优化任务</span>
        <h1>自动优化运行</h1>
        <p>查看实验执行过程、Agent 优化记录及停止依据。</p>
      </header>
      {error ? (
        <div className="studio-alert danger" role="alert">
          <strong>自主优化暂时无法继续</strong>
          <p>{error}</p>
          {!readOnly ? <button
            className="secondary-button compact"
            disabled={running}
            onClick={retry}
          >
            <RefreshCcw size={15} />
            重新同步并继续
          </button> : null}
        </div>
      ) : null}

      <section
        className={`studio-panel run-hero-panel agent-run-hero ${failed ? "danger" : cancelled ? "cancelled" : session.status === "completed" ? "success" : ""}`}
        aria-live="polite"
      >
        <div className="agent-run-hero-heading">
          <div>
            <span className="studio-kicker">运行概览</span>
            <h2>{overviewHeadline}</h2>
            <p className="agent-run-reason">
              <strong>{terminal ? "停止原因" : "继续原因"}：</strong>
              {terminal
                ? stopDetail
                : waiting
                  ? "运行已授权，正在等待自动启动。"
                  : latestRound?.became_current_best
                    ? "候选已晋升，继续检查目标与剩余预算。"
                    : "预算与安全边界允许继续搜索候选。"}
            </p>
          </div>
          <span className={`studio-status-pill ${session.status}`}>
            {agentStatusLabel(session.status)}
          </span>
        </div>
        <div className="studio-metric-strip agent-run-summary-grid">
          <Metric
            label="当前最优候选"
            value={best ? modelLabel(best.model_id) : "尚未产生候选"}
          />
          <Metric
            label="主要指标"
            value={
              best
                ? `${metricLabel(best.metric)} ${best.primary_score.toFixed(4)}`
                : primaryObjective
                  ? `${metricLabel(primaryObjective.metric)} · 等待评估`
                  : "等待评估"
            }
          />
          <Metric
            label={objectiveState.label}
            value={objectiveState.value}
          />
          <Metric
            label="优化进度"
            value={`${session.budget_consumption.rounds_used} / ${session.authorization.budget_grant.max_rounds} 轮`}
          />
          <Metric
            label="试验用量"
            value={`${session.budget_consumption.trials_used} / ${session.authorization.budget_grant.max_total_trials}`}
          />
          <Metric label="运行耗时" value={formatDuration(elapsedSeconds)} />
        </div>
        <div className="agent-mode-context" aria-label="当前 Agent 优化模式">
          <span>优化模式</span>
          <strong>
            {session.agent_optimization_mode === "llm_guided"
              ? "DeepSeek 辅助自动优化"
              : "规则自动优化"}
          </strong>
          <small>
            {session.agent_optimization_mode === "llm_guided"
              ? "DeepSeek 负责生成候选建议，实际动作仍以安全检查与 Agent 决策为准。"
              : "使用 AutoLab 内置规则生成并执行优化动作。"}
          </small>
        </div>
      </section>

      <section className="studio-panel agent-process-panel">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">实验执行流程</span>
            <h2>六个固定执行阶段</h2>
          </div>
          <span className="studio-status-pill">
            {session.status === "completed"
              ? "流程已完成"
              : terminal
                ? agentStatusLabel(session.status)
                : `正在执行第 ${activeRound} 轮`}
          </span>
        </div>
        <div className="agent-process-grid">
          {processSteps.map((step, index) => (
            <article
              className={`agent-process-step ${step.tone}`}
              key={step.name}
            >
              <span className="process-index">{index + 1}</span>
              <div>
                <strong>{step.name}</strong>
                <small>{step.status}</small>
                <p>{step.result}</p>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className="studio-panel agent-iteration-panel">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">Agent 优化迭代记录</span>
            <h2>按轮次查看优化动作、候选变化与后续决策</h2>
          </div>
        </div>
        <div className="agent-iteration-list">
          {detail.rounds.map((round) => {
            const action = detail.actions.find(
              (item) => item.round_id === round.round_id,
            );
            const candidate = detail.candidate_plans.find(
              (item) => item.round_id === round.round_id,
            );
            const models =
              candidate?.plan.models.included
                .map((item) => modelLabel(item.id))
                .join("、") || "等待方案生成";
            const unhandled = Array.isArray(action?.trigger.unhandled_insights)
              ? (action!.trigger.unhandled_insights as Array<
                  Record<string, unknown>
                >)
              : [];
            const parameterLimitation =
              typeof action?.trigger.parameter_space_limitation === "string"
                ? action.trigger.parameter_space_limitation
                : null;
            const imbalanceLimitation =
              typeof action?.trigger.class_imbalance_limitation === "string"
                ? action.trigger.class_imbalance_limitation
                : null;
            const continueReason =
              terminal && round.round_id === latestRound?.round_id
                ? stopDetail
                : round.became_current_best
                  ? "候选已晋升，继续检查目标与剩余预算"
                  : "保留当前最优候选，并检查是否还有合法动作";
            return (
              <details
                className="agent-iteration-card"
                open={expandedRoundIds.has(round.round_id)}
                onToggle={(event) => {
                  const isOpen = event.currentTarget.open;
                  setExpandedRoundIds((current) => {
                    const next = new Set(current);
                    if (isOpen) next.add(round.round_id);
                    else next.delete(round.round_id);
                    return next;
                  });
                }}
                key={round.round_id}
              >
                <summary className="agent-iteration-summary">
                  <div>
                    <span className="studio-kicker">
                      第 {round.round_number} 轮 ·{" "}
                      {round.round_number === 1 ? "Baseline" : "Optimization"}
                    </span>
                    <h3>
                      {action
                        ? agentActionLabel(action.action_type)
                        : round.round_number === 1
                          ? "建立基线实验"
                          : "执行候选方案"}
                    </h3>
                  </div>
                  <span className={`studio-status-pill ${round.status}`}>
                    {roundStatusLabel(round.status)}
                  </span>
                </summary>
                <div className="agent-iteration-body">
                  <div className="agent-round-summary-grid">
                  <Metric
                    label="优化动作"
                    value={action ? agentActionLabel(action.action_type) : "建立执行方案"}
                  />
                  <Metric
                    label="候选结果"
                    value={
                      round.candidate_ref
                        ? `${modelLabel(round.candidate_ref.model_id)} · ${metricLabel(round.candidate_ref.metric)} ${round.candidate_ref.primary_score.toFixed(4)}`
                        : roundEndReasonLabel(round.end_reason)
                    }
                  />
                  <Metric
                    label="指标变化"
                    value={metricChangePresentation(
                      round,
                      session.goal.minimum_primary_delta,
                    )}
                  />
                  <Metric
                    label="轮次决策"
                    value={roundDecisionPresentation(round)}
                  />
                  <Metric
                    label="后续决策"
                    value={continueReason}
                  />
                  <Metric
                    label="决策来源"
                    value={decisionSourcePresentation(round, action)}
                  />
                  </div>
                  {round.llm_guidance ? <section className="agent-round-guidance">
                    <strong>DeepSeek 建议与采用情况</strong>
                    <p>
                      {round.llm_guidance.adopted_by_agent
                        ? "本轮已采用通过安全检查的 DeepSeek 建议。"
                        : `本轮未采用 DeepSeek 建议，实际执行规则自动优化。原因：${guidanceReason(round.llm_guidance.not_adopted_reason ?? round.llm_guidance.fallback_reason)}`}
                    </p>
                  </section> : null}
                  <div className="agent-round-detail-grid">
                  <Metric label="本轮目标" value={round.round_objective} />
                  <Metric label="训练模型" value={models} />
                  <Metric
                    label="执行阶段"
                    value={
                      roundRuns[round.round_id]
                        ? runStageLabel(roundRuns[round.round_id].current_stage)
                        : roundStatusLabel(round.status)
                    }
                  />
                  <Metric
                    label="本轮消耗"
                    value={`${round.trials_consumed ?? 0} Trial · ${(round.runtime_minutes ?? 0).toFixed(2)} 分钟`}
                  />
                  </div>
                  <div className="agent-round-explanation">
                  <p>
                    <strong>Agent 分析：</strong>
                    {String(
                      action?.trigger.reason ??
                        (round.round_number === 1
                          ? "先执行已确认方案，建立可比较基线。"
                          : "等待结果分析。"),
                    )}
                  </p>
                  <p>
                    <strong>调整动作：</strong>
                    {action
                      ? agentActionLabel(action.action_type)
                      : "尚未生成动作"}
                  </p>
                  {parameterLimitation ? (
                    <p className="studio-note">
                      <strong>参数空间能力：</strong>
                      {parameterLimitation}
                    </p>
                  ) : null}
                  {imbalanceLimitation ? <p className="studio-note"><strong>少数类优化能力：</strong>{imbalanceLimitation}</p> : null}
                  {candidate?.plan_deltas?.map((delta, index) =>
                    delta.operation_type === "allocate_model_trials" ? (
                      <div className="agent-plan-delta agent-trial-allocation" key={`${delta.target_model_id}-${index}`}>
                        <strong>Trial 分配 · {modelLabel(delta.target_model_id)}</strong>
                        <p>上一轮：{delta.previous_rank ? `排名第 ${delta.previous_rank}` : "无有效排名"} · 指标 {delta.previous_score == null ? "—" : delta.previous_score.toFixed(4)} · CV 波动 {delta.cv_std == null ? "—" : delta.cv_std.toFixed(4)}</p>
                        <p>配额：{delta.before_trials} → <strong>{delta.after_trials} Trial</strong>（{delta.after_trials >= delta.before_trials ? "增加" : "减少"} {Math.abs(delta.after_trials - delta.before_trials)}）</p>
                        <p>分配原因：{delta.reason}</p>
                        <p>预计本轮分配：{delta.expected_total_trials} · 分配前剩余预算：{delta.remaining_budget}</p>
                        {delta.quota_limited_by_grid ? <p className="studio-note">该模型可用参数组合少于分配 Trial，实际执行 Trial 数以可用组合为准（预计 {delta.expected_actual_trials}）。</p> : null}
                        <p>校验结果：{delta.validator_result === "passed" ? "Validator 通过" : "Validator 未通过"} · {delta.compiler_result === "passed" ? "Compiler 通过，已在本轮真实 Run 生效" : "等待 Compiler"}</p>
                      </div>
                    ) : delta.operation_type === "set_class_weight_policy" || delta.operation_type === "tune_decision_threshold" || delta.operation_type === "class_imbalance_strategy_preview" ? (
                      <div className="agent-plan-delta agent-minority-optimization" key={`${delta.target_model_id}-${index}`}>
                        <strong>少数类优化 · {agentActionLabel(delta.operation_type)}</strong>
                        <p>模型：{modelLabel(delta.target_model_id)} · 目标类别：{delta.target_class_label}</p>
                        <p>调整前：{String(delta.before ?? "未启用")} → 调整后：{String(delta.after)}</p>
                        <p>触发原因：{delta.reason}</p>
                        <p>Recall：{String(delta.precision_recall_tradeoff.recall_before ?? "待验证")} → {String(delta.precision_recall_tradeoff.recall_after ?? "待下一轮验证")}</p>
                        <p>Precision：{String(delta.precision_recall_tradeoff.precision_before ?? "待验证")} → {String(delta.precision_recall_tradeoff.precision_after ?? "待下一轮验证")}</p>
                        <p>主指标变化：{String(delta.expected_effect.primary_metric_change ?? delta.expected_effect.primary_metric ?? "待下一轮 OOF 验证")}</p>
                        <p className="studio-note">风险说明：{delta.risk_notice}</p>
                        <p>校验结果：{delta.validator_result === "passed" ? "Validator 通过" : "Validator 未通过"} · {delta.compiler_result === "passed" ? "Compiler 通过，已在本轮真实 Run 生效" : "等待 Compiler"}</p>
                      </div>
                    ) : "target_parameter" in delta ? (
                    <div
                      className="agent-plan-delta"
                      key={`${delta.target_model_id}-${delta.target_parameter}-${index}`}
                    >
                      <strong>
                        Plan Delta · {agentActionLabel(delta.operation_type)}
                      </strong>
                      <p>
                        模型：{modelLabel(delta.target_model_id)} · 参数：
                        <code>{delta.target_parameter}</code>
                      </p>
                      <p>
                        调整前：{formatRange(delta.before_values)} → 调整后：
                        {formatRange(delta.after_values)}
                      </p>
                      <p>原因：{delta.reason}</p>
                      <p>
                        预计 Trial 变化：
                        {delta.estimated_trial_increment >= 0 ? "+" : ""}
                        {delta.estimated_trial_increment} · 授权：
                        {delta.authorization_result === "allowed"
                          ? "通过"
                          : "未通过"}
                      </p>
                      <p>
                        校验结果：
                        {delta.validator_result === "passed"
                          ? "Validator 通过"
                          : "Validator 未通过"}{" "}
                        ·{" "}
                        {delta.compiler_result === "passed"
                          ? "Compiler 通过，已在本轮真实 Run 生效"
                          : "等待 Compiler"}
                      </p>
                    </div>
                    ) : null,
                  )}
                  {round.comparison_result ? (
                    <div className="agent-plan-delta agent-multi-objective">
                      <strong>多目标判断 · {({ performance: "性能优先", stability: "稳定性优先", minority: "少数类优先", deployment: "部署优先", custom: "自定义" } as Record<string, string>)[round.comparison_result.template] ?? "性能优先"}</strong>
                      <p className="studio-note">主目标 · 少数类 / 最差类别 Recall · CV 稳定性 · Flash / 模型大小 · 部署优先状态</p>
                      {round.candidate_ref?.objective_metrics?.evidence_status === "available" ? <p>本轮少数类指标：minority Recall {String(round.candidate_ref.objective_metrics.minority_recall ?? "—")} · worst-class Recall {String(round.candidate_ref.objective_metrics.worst_class_recall ?? "—")} · 少数类 Precision {String(round.candidate_ref.objective_metrics.minority_precision ?? "—")} · Macro F1 {String(round.candidate_ref.objective_metrics.macro_f1 ?? "—")}</p> : null}
                      {round.comparison_result.guardrails.map((guardrail) => (
                        <p key={guardrail.guardrail_id}>
                          {guardrail.label}：<strong>{({ satisfied: "满足", violated: "违反", evidence_missing: "证据不足", unsupported: "当前不支持" } as Record<string, string>)[guardrail.status]}</strong>
                          {guardrail.class_label ? `（类别 ${guardrail.class_label}）` : ""} · {guardrail.reason}
                        </p>
                      ))}
                      <p><strong>晋升判断：</strong>{round.comparison_result.promotion_decision === "promote" ? "晋升为当前最佳" : "不自动晋升"}</p>
                      {round.comparison_result.deployment_friendly ? <p className="studio-note">该候选分数位于容差带内，但更小或更稳定，作为部署友好候选保留；不宣称为性能最佳。</p> : null}
                    </div>
                  ) : null}
                  {round.comparison_result?.reasons.map((reason) => (
                    <p key={reason}>
                      <strong>晋升判断：</strong>
                      {reason}
                    </p>
                  ))}
                  {unhandled.map((item, index) => (
                    <p className="studio-note" key={String(item.id ?? index)}>
                      <strong>已识别风险：</strong>
                      {String(item.title ?? item.description ?? "风险已记录")}
                      ；当前版本暂无对应自动处理动作。
                    </p>
                  ))}
                  <p>
                    <strong>
                      {terminal && round.round_id === latestRound?.round_id
                        ? "停止原因"
                        : "下一步"}
                      ：
                    </strong>
                    {continueReason}
                  </p>
                  </div>
                </div>
              </details>
            );
          })}
        </div>
      </section>

      <details className="studio-panel agent-technical-details agent-evidence-hub">
        <summary>高级运行证据</summary>
        <div className="agent-evidence-content">
          <details className="agent-evidence-disclosure">
            <summary>
              <span>原始训练日志</span>
              <small>按轮次查看模型训练输出</small>
            </summary>
            <section className="agent-run-logs agent-evidence-section">
              {detail.rounds.some((round) => round.run_id) ? (
                <>
                  <div
                    className="agent-round-tabs"
                    role="tablist"
                    aria-label="选择优化轮次日志"
                  >
                    {detail.rounds
                      .filter((round) => round.run_id)
                      .map((round) => (
                        <button
                          key={round.round_id}
                          type="button"
                          role="tab"
                          aria-selected={selectedRound?.round_id === round.round_id}
                          className={
                            selectedRound?.round_id === round.round_id ? "active" : ""
                          }
                          onClick={() => setSelectedRoundId(round.round_id)}
                        >
                          第 {round.round_number} 轮
                        </button>
                      ))}
                  </div>
                  <div className="agent-log-summary">
                    <span>动作：<strong>{selectedAction ? agentActionLabel(selectedAction.action_type) : "建立执行方案"}</strong></span>
                    <span>阶段：<strong>{selectedRun ? runStageLabel(selectedRun.current_stage) : "正在读取"}</strong></span>
                    <span>成功模型：<strong>{successfulModelCountLabel(selectedRun, Boolean(selectedRound?.candidate_ref))}</strong></span>
                    <span>失败模型：<strong>{failedModelCountLabel(selectedRun)}</strong></span>
                  </div>
                  {selectedRun && !selectedRun.completed_models.length && Boolean(selectedRound?.candidate_ref) ? (
                    <p className="agent-log-count-note">训练明细已记录在日志中，完整的结构化成功模型计数暂未提供。</p>
                  ) : null}
                  {logError ? <div className="studio-alert warning" role="status">{logError}</div> : null}
                  <pre className="log-block">
                    {selectedRun?.log_lines.length
                      ? selectedRun.log_lines.join("\n")
                      : selectedRun
                        ? "本轮没有保存训练日志。"
                        : "正在读取本轮真实运行日志…"}
                  </pre>
                </>
              ) : (
                <div className="agent-empty-state">
                  <FileText size={22} />
                  <p>{running ? "首轮完成后将在这里显示真实训练日志。" : "该会话尚未产生训练日志。"}</p>
                </div>
              )}
            </section>
          </details>

          <details className="agent-evidence-disclosure">
            <summary>
              <span>Agent 决策链</span>
              <small>查看实际决策、建议采用与安全校验记录</small>
            </summary>
            <section className="agent-evidence-section">
              {detail.rounds.some((round) => round.llm_guidance) ? (
                <div className="agent-guidance-audit-list">
                  {detail.rounds.filter((round) => round.llm_guidance).map((round) => {
                    const guidance = round.llm_guidance!;
                    const action = detail.actions.find((item) => item.round_id === round.round_id);
                    return <article key={round.round_id}>
                      <div className="agent-guidance-audit-heading">
                        <strong>第 {round.round_number} 轮 · DeepSeek 建议与采纳记录</strong>
                        <small>{decisionSourcePresentation(round, action)}</small>
                      </div>
                      <div className="studio-metric-strip agent-guidance-audit-grid">
                        <Metric label="是否调用 DeepSeek" value={guidance.llm_called ? "是" : "否"}/>
                        <Metric label="是否生成建议" value={guidance.proposal_generated ? "是" : "否"}/>
                        <Metric label="安全检查" value={guidance.proposal_generated ? (guidance.policy_gate_result.passed ? "安全检查通过" : "安全检查未通过") : "未执行"}/>
                        <Metric label="是否被 Agent 自动采纳" value={guidance.adopted_by_agent ? "是" : "否"}/>
                        <Metric label="是否回退规则 Agent" value={guidance.final_decision_source === "rule_fallback" ? "是" : "否"}/>
                        <Metric label="最终采用" value={finalDecisionLabel(guidance.final_decision_source)}/>
                        <Metric label="Proposal ID" value={guidance.proposal_id ?? "未生成"}/>
                        <Metric label="采纳 / 拒绝 Delta" value={`${guidance.accepted_delta_count} / ${guidance.rejected_delta_count}`}/>
                      </div>
                      {guidance.proposal_summary.length ? <p>{guidance.proposal_summary.join("；")}</p> : null}
                      {!guidance.adopted_by_agent ? <p className="studio-note">未采纳或回退原因：{guidanceReason(guidance.not_adopted_reason ?? guidance.fallback_reason)}</p> : null}
                    </article>;
                  })}
                </div>
              ) : null}
              {detail.lineage.length ? (
                <div className="agent-decision-feed">
                  {detail.lineage.slice(-12).map((event) => {
                    const presentation = lineageEventPresentation(event, detail.rounds);
                    return <article key={event.lineage_event_id}>
                      <strong>{presentation.title}</strong>
                      <p>{presentation.reason}</p>
                      <small>{actorLabel(event.actor_type)} · {new Date(event.timestamp).toLocaleString("zh-CN", { hour12: false })}</small>
                    </article>;
                  })}
                </div>
              ) : (
                <div className="agent-empty-state">
                  <Bot size={22} />
                  <p>Agent 正在初始化，决策产生后会自动记录原因和结果。</p>
                </div>
              )}
            </section>
          </details>

          <details className="agent-evidence-disclosure">
            <summary>
              <span>运行环境与预算</span>
              <small>查看会话、模型服务和授权边界</small>
            </summary>
            <section className="agent-evidence-section">
              <div className="run-source-grid agent-environment-grid">
                <Metric label="会话编号" value={session.session_id}/>
                <Metric label="优化模式" value={session.agent_optimization_mode === "llm_guided" ? "DeepSeek 辅助自动优化" : "规则自动优化"}/>
                <Metric label="Provider / Model" value={session.agent_optimization_mode === "llm_guided" ? `${session.llm_provider ?? "未记录"} / ${session.llm_model ?? "未记录"}` : "不调用 LLM"}/>
                <Metric label="新一轮启动时间预算" value={`${session.authorization.budget_grant.max_runtime_minutes} 分钟`}/>
                <Metric label="最大优化轮次" value={session.authorization.budget_grant.max_rounds}/>
                <Metric label="最大试验次数" value={session.authorization.budget_grant.max_total_trials}/>
                <Metric label="最小有效提升" value={session.goal.minimum_primary_delta.toFixed(4)}/>
                <Metric label="验证指标" value={primaryObjective ? metricLabel(primaryObjective.metric) : "未保存"}/>
              </div>
            </section>
          </details>
        </div>
      </details>

      {terminal && best ? (
        <section className="studio-panel run-completion-action">
          <div>
            <span className="studio-kicker">下一步</span>
            <p>完整模型评估、指标分析和交付信息请进入结果页查看。</p>
          </div>
          <button className="primary-button" onClick={() => navigate("results")}>
            查看实验结果
            <ArrowRight size={17}/>
          </button>
        </section>
      ) : null}
      {terminal && !best ? (
        <div className="studio-alert warning">
          <AlertTriangle size={18} />
          <div>
            <strong>{cancelled ? "运行已取消，未产生可用候选" : "自主优化没有产生可用候选"}</strong>
            <p>请查看本页运行日志和停止原因，再返回实验设计调整配置。</p>
          </div>
        </div>
      ) : null}
    </section>
  );
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="studio-metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function objectiveReached(
  objective: { operator: string; target_value: number | null } | undefined,
  score: number,
) {
  if (!objective?.target_value && objective?.target_value !== 0) return false;
  return objective.operator === "<="
    ? score <= objective.target_value
    : score >= objective.target_value;
}

function formatRange(values: unknown[]) {
  return `[${values.map((value) => (value === null ? "不限" : String(value))).join(", ")}]`;
}

function roundStatusLabel(status: string) {
  return (
    (
      {
        ready: "等待执行",
        running: "训练中",
        analyzing: "结果分析中",
        completed: "已完成",
        failed: "执行失败",
      } as Record<string, string>
    )[status] ?? "状态同步中"
  );
}

function formatDuration(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const rest = seconds % 60;
  return hours
    ? `${hours}小时 ${minutes}分 ${rest}秒`
    : minutes
      ? `${minutes}分 ${rest}秒`
      : `${rest}秒`;
}
