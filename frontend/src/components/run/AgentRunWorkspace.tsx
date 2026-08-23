import {
  AlertTriangle,
  BarChart3,
  Bot,
  CheckCircle2,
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
  stopReasonLabel,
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
  const failed = session.status === "failed" || session.status === "cancelled";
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
    ) ?? primaryObjective;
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
  const latestAction = latestRound
    ? detail.actions.find((action) => action.round_id === latestRound.round_id)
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
  const stopDetail = stopReasonDetail(
    session.stop_resolution?.primary_reason,
    detail.rounds.filter((round) => Boolean(round.run_id)).length,
    session.stop_resolution?.evidence ?? [],
  );
  const processSteps = buildProcessSteps(
    detail,
    running,
    terminal,
    Boolean(best),
  );
  return (
    <section className="studio-page agent-run-workspace core-console-page">
      <StepPills current="run" navigate={navigate} historicalRunId={historicalRunId ?? best?.run_id ?? latestRound?.run_id ?? null} />
      <header className="studio-page-header">
        <span className="studio-kicker">自动优化任务</span>
        <h1>
          {terminal
            ? "自动优化已结束"
            : waiting
              ? "授权完成，正在自动启动"
              : "自动优化正在执行"}
        </h1>
        <p>
          Agent
          会在授权范围内连续完成实验和决策，满足停止条件后自动结束，无需人工逐轮确认。
        </p>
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
        className={`studio-panel run-hero-panel agent-run-hero ${failed ? "danger" : terminal ? "success" : ""}`}
        aria-live="polite"
      >
        <div className="agent-run-hero-heading">
          <div>
            <span className="studio-kicker">运行状态摘要</span>
            <h2>{terminal ? stopDetail : `正在执行第 ${activeRound} 轮优化`}</h2>
            <p>会话编号：{session.session_id}</p>
          </div>
          <span className={`studio-status-pill ${session.status}`}>
            {agentStatusLabel(session.status)}
          </span>
        </div>
        <div className="studio-metric-strip agent-run-summary-grid">
          <Metric
            label="当前 Round"
            value={`${session.budget_consumption.rounds_used} / ${session.authorization.budget_grant.max_rounds}`}
          />
          <Metric
            label="已用 Trial"
            value={`${session.budget_consumption.trials_used} / ${session.authorization.budget_grant.max_total_trials}`}
          />
          <Metric label="运行耗时" value={formatDuration(elapsedSeconds)} />
          <Metric
            label="当前最佳模型"
            value={best ? modelLabel(best.model_id) : "尚未产生"}
          />
          <Metric
            label="当前最佳指标"
            value={best ? best.primary_score.toFixed(4) : "尚未产生"}
          />
          <Metric
            label="是否达标"
            value={best ? (targetReached ? "已达到" : "尚未达到") : "等待 Baseline"}
          />
          <Metric
            label={terminal ? "停止原因" : "继续原因"}
            value={
              terminal
                ? stopReasonLabel(session.stop_resolution?.primary_reason)
                : latestRound?.became_current_best
                  ? "候选已晋升，继续检查目标与预算"
                  : "预算与安全边界允许继续"
            }
          />
        </div>
      </section>

      <section className="agent-mode-strip" aria-label="当前 Agent 优化模式">
        <div>
          <strong>
            当前优化模式：
            {session.agent_optimization_mode === "llm_guided"
              ? "DeepSeek 辅助自动优化"
              : "规则自动优化"}
          </strong>
          <p>
            {session.agent_optimization_mode === "llm_guided"
              ? "运行过程中调用 DeepSeek 生成候选建议；建议通过安全检查和执行能力检查后，才可能被 Agent 自动采纳。"
              : "使用 AutoLab 内置规则进行自动优化，不调用 DeepSeek。"}
          </p>
        </div>
        {session.agent_optimization_mode === "llm_guided" ? (
          <small>
            Provider / Model：
            {session.llm_provider ?? "未记录"} / {session.llm_model ?? "未记录"}
          </small>
        ) : null}
      </section>

      <section className="studio-panel agent-process-panel">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">自动执行流程</span>
            <h2>从数据到最终交付的 6 个阶段</h2>
          </div>
          <span className="studio-status-pill">
            {terminal ? "流程已停止" : `正在执行第 ${activeRound} 轮`}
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

      <section className="studio-panel agent-current-round">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">当前 / 最近一轮</span>
            <h2>
              {latestRound
                ? `第 ${latestRound.round_number} 轮执行情况`
                : "正在准备首轮实验"}
            </h2>
          </div>
          {running && !terminal ? (
            <span className="inline-status">
              <RefreshCcw size={14} /> 本轮处理中
            </span>
          ) : null}
        </div>
        {latestRound ? (
          <div className="run-source-grid agent-round-facts">
            <Metric label="本轮目标" value={latestRound.round_objective} />
            <Metric
              label="Agent动作"
              value={
                latestAction
                  ? agentActionLabel(latestAction.action_type)
                  : "正在生成"
              }
            />
            <Metric
              label="执行阶段"
              value={
                roundRuns[latestRound.round_id]
                  ? runStageLabel(roundRuns[latestRound.round_id].current_stage)
                  : roundStatusLabel(latestRound.status)
              }
            />
            <Metric
              label="本轮结果"
              value={roundEndReasonLabel(latestRound.end_reason)}
            />
            <Metric
              label="候选表现"
              value={
                latestRound.candidate_ref
                  ? `${modelLabel(latestRound.candidate_ref.model_id)} · ${latestRound.candidate_ref.primary_score.toFixed(4)}`
                  : "等待本轮完成"
              }
            />
            <Metric
              label="晋升结果"
              value={
                latestRound.became_current_best
                  ? "已晋升为当前最佳"
                  : "保留原有最佳"
              }
            />
          </div>
        ) : (
          <div className="agent-empty-state">
            <Bot size={22} />
            <p>Agent 正在建立首轮候选方案，完成后会显示真实执行信息。</p>
          </div>
        )}
        {latestRound?.llm_guidance ? (
          <div className="latest-guidance-summary">
            <div className="studio-metric-strip">
              <Metric
                label="是否调用 DeepSeek"
                value={latestRound.llm_guidance.llm_called ? "是" : "否"}
              />
              <Metric
                label="是否被 Agent 采纳"
                value={latestRound.llm_guidance.adopted_by_agent ? "是" : "否"}
              />
              <Metric
                label="最终采用"
                value={finalDecisionLabel(
                  latestRound.llm_guidance.final_decision_source ??
                    "rule_fallback",
                )}
              />
              <Metric
                label="未采纳原因"
                value={
                  latestRound.llm_guidance.adopted_by_agent
                    ? "已采纳，无未采纳原因"
                    : guidanceReason(
                        latestRound.llm_guidance.not_adopted_reason ??
                          latestRound.llm_guidance.fallback_reason,
                      )
                }
              />
            </div>
          </div>
        ) : null}
      </section>

      <section className="studio-panel agent-iteration-panel">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">Agent 多轮迭代日志</span>
            <h2>为什么改、改了什么、结果是否变好</h2>
          </div>
          <Bot size={20} />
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
            const reached = Boolean(
              round.candidate_ref &&
              objectiveReached(
                targetObjective,
                round.candidate_ref.primary_score,
              ),
            );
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
                  ? "候选已晋升，继续检查目标与预算"
                  : "保留当前最佳，并检查是否还有合法动作";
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
                      Round {round.round_number} ·{" "}
                      {round.round_number === 1 ? "Baseline" : "Optimization"}
                    </span>
                    <h3>
                      {round.round_number === 1 ? "建立基线实验" : "优化实验"}
                    </h3>
                  </div>
                  <span className={`studio-status-pill ${round.status}`}>
                    {roundStatusLabel(round.status)}
                  </span>
                </summary>
                <div className="agent-iteration-body">
                <div className="agent-round-summary-grid">
                  <Metric
                    label="做了什么"
                    value={action ? agentActionLabel(action.action_type) : "建立执行方案"}
                  />
                  <Metric
                    label="为什么做"
                    value={
                      round.round_number === 1
                        ? "执行已确认方案，建立可比较的 Baseline。"
                        : round.became_current_best
                          ? "本轮候选带来有效提升，更新当前最佳方案。"
                          : round.candidate_ref
                            ? "本轮候选未带来有效提升，保留当前最佳方案。"
                            : "按授权目标执行本轮候选方案。"
                    }
                  />
                  <Metric
                    label="结果如何"
                    value={
                      round.candidate_ref
                        ? `${modelLabel(round.candidate_ref.model_id)} · ${round.candidate_ref.primary_score.toFixed(4)}`
                        : roundEndReasonLabel(round.end_reason)
                    }
                  />
                  <Metric
                    label={terminal && round.round_id === latestRound?.round_id ? "停止原因" : "是否继续"}
                    value={continueReason}
                  />
                </div>
                <details className="round-advanced-evidence compact-disclosure">
                  <summary>本轮高级运行证据</summary>
                {round.llm_guidance ? <section className="insight-section">
                  <h4>DeepSeek 建议与采纳记录</h4>
                  <div className="studio-metric-strip">
                    <Metric label="当前优化模式" value="DeepSeek 辅助自动优化"/>
                    <Metric label="是否调用 DeepSeek" value={round.llm_guidance.llm_called ? "是" : "否"}/>
                    <Metric label="是否生成建议" value={round.llm_guidance.proposal_generated ? "是" : "否"}/>
                    <Metric label="安全检查" value={round.llm_guidance.proposal_generated ? (round.llm_guidance.policy_gate_result.passed ? "安全检查通过" : "安全检查未通过") : "未执行"}/>
                    <Metric label="是否被 Agent 自动采纳" value={round.llm_guidance.adopted_by_agent ? "是" : "否"}/>
                    <Metric label="是否回退规则 Agent" value={(round.llm_guidance.final_decision_source ?? "rule_fallback") === "rule_fallback" ? "是" : "否"}/>
                    <Metric label="最终采用" value={finalDecisionLabel(round.llm_guidance.final_decision_source ?? "rule_fallback")}/>
                  </div>
                  <details className="llm-guidance-details compact-disclosure">
                    <summary>DeepSeek 技术证据</summary>
                    <div className="studio-metric-strip">
                      <Metric label="Proposal ID" value={round.llm_guidance.proposal_id ?? "未生成"}/>
                      <Metric label="采纳 Delta 数" value={round.llm_guidance.accepted_delta_count ?? round.llm_guidance.accepted_deltas.length}/>
                      <Metric label="拒绝 Delta 数" value={round.llm_guidance.rejected_delta_count ?? round.llm_guidance.rejected_deltas.length}/>
                    </div>
                    {round.llm_guidance.proposal_summary.length ? <p>{round.llm_guidance.proposal_summary.join("；")}</p> : null}
                    {round.llm_guidance.accepted_deltas.length ? <p>采纳动作：{round.llm_guidance.accepted_deltas.map((item) => String(item.action_type ?? item.delta_type ?? "受控 Delta")).join("、")}</p> : null}
                  </details>
                  {!round.llm_guidance.adopted_by_agent && round.llm_guidance.not_adopted_reason ? <div className="studio-alert warning">
                    {round.llm_guidance.not_adopted_reason === "no_matching_safe_candidate"
                      ? "DeepSeek 已生成优化建议，并通过安全检查；但本轮建议没有与规则 Agent 的安全候选动作匹配，系统已按保守策略使用规则自动优化。"
                      : `DeepSeek 建议未被采纳，本轮最终采用规则自动优化。原因：${guidanceReason(round.llm_guidance.not_adopted_reason)}`}
                  </div> : null}
                </section> : null}
                <div className="agent-round-detail-grid">
                  <Metric label="本轮目标" value={round.round_objective} />
                  <Metric label="训练模型" value={models} />
                  <Metric
                    label="最佳模型"
                    value={
                      round.candidate_ref
                        ? modelLabel(round.candidate_ref.model_id)
                        : "尚未产生"
                    }
                  />
                  <Metric
                    label="主要指标"
                    value={
                      round.candidate_ref
                        ? round.candidate_ref.primary_score.toFixed(4)
                        : "尚未产生"
                    }
                  />
                  <Metric
                    label="是否达到目标"
                    value={
                      round.candidate_ref
                        ? reached
                          ? "已达到"
                          : "未达到"
                        : "等待评估"
                    }
                  />
                  <Metric
                    label="与上一轮比较"
                    value={
                      round.comparison_result?.primary_delta == null
                        ? round.round_number === 1
                          ? "Baseline"
                          : "证据不足"
                        : formatDelta(round.comparison_result.primary_delta)
                    }
                  />
                  <Metric
                    label="是否晋升"
                    value={
                      round.became_current_best ? "已成为当前最佳" : "未晋升"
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
                </details>
                </div>
              </details>
            );
          })}
        </div>
      </section>

      <details className="studio-panel agent-technical-details agent-evidence-hub">
        <summary>高级运行证据</summary>
        <div className="agent-evidence-content">
        <section className="agent-run-logs agent-evidence-section">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">真实运行记录</span>
            <h2>训练日志 / 技术日志</h2>
          </div>
          <FileText size={20} />
        </div>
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
              <span>
                动作：
                <strong>
                  {selectedAction
                    ? agentActionLabel(selectedAction.action_type)
                    : "建立执行方案"}
                </strong>
              </span>
              <span>
                阶段：
                <strong>
                  {selectedRun
                    ? runStageLabel(selectedRun.current_stage)
                    : "正在读取"}
                </strong>
              </span>
              <span>
                成功模型：
                <strong>
                  {successfulModelCountLabel(
                    selectedRun,
                    Boolean(selectedRound?.candidate_ref),
                  )}
                </strong>
              </span>
              <span>
                失败模型：
                <strong>{failedModelCountLabel(selectedRun)}</strong>
              </span>
            </div>
            {selectedRun &&
            !selectedRun.completed_models.length &&
            Boolean(selectedRound?.candidate_ref) ? (
              <p className="agent-log-count-note">
                训练明细已记录在日志中，完整的结构化成功模型计数暂未提供。
              </p>
            ) : null}
            {logError ? (
              <div className="studio-alert warning" role="status">
                {logError}
              </div>
            ) : null}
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
            <p>
              {running
                ? "首轮完成后将在这里显示真实训练日志。"
                : "该会话尚未产生训练日志。"}
            </p>
          </div>
        )}
        </section>

        <section className="agent-evidence-section">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">优化策略</span>
            <h2>Agent 决策记录</h2>
          </div>
          <Bot size={20} />
        </div>
        {detail.lineage.length ? (
          <div className="agent-decision-feed">
            {detail.lineage.slice(-12).map((event) => {
              const presentation = lineageEventPresentation(event, detail.rounds);
              return <article key={event.lineage_event_id}>
                <strong>{presentation.title}</strong>
                <p>{presentation.reason}</p>
                <small>
                  {actorLabel(event.actor_type)} ·{" "}
                  {new Date(event.timestamp).toLocaleString("zh-CN", {
                    hour12: false,
                  })}
                </small>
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

        <section className="agent-evidence-section">
        <div className="studio-section-heading">
          <div>
            <span className="studio-kicker">运行边界</span>
            <h2>预算与技术信息</h2>
          </div>
        </div>
        <div className="run-source-grid">
          <Metric
            label="新一轮启动时间预算"
            value={`${session.authorization.budget_grant.max_runtime_minutes} 分钟`}
          />
          <Metric
            label="最大优化轮次"
            value={session.authorization.budget_grant.max_rounds}
          />
          <Metric
            label="最大试验次数"
            value={session.authorization.budget_grant.max_total_trials}
          />
          <Metric
            label="最小有效提升"
            value={session.goal.minimum_primary_delta.toFixed(4)}
          />
          <Metric
            label="验证指标"
            value={
              primaryObjective ? metricLabel(primaryObjective.metric) : "未保存"
            }
          />
        </div>
        </section>
        </div>
      </details>

      {terminal && best ? (
        <section className="studio-panel agent-final-output">
          <div className="studio-section-heading">
            <div>
              <span className="studio-kicker">最终输出</span>
              <h2>
                {targetReached ? "已达到性能目标" : "已保留预算内最佳结果"}
              </h2>
              <p>
                {stopReasonLabel(session.stop_resolution?.primary_reason)} ·
                最佳模型 {modelLabel(best.model_id)} ·{" "}
                {best.primary_score.toFixed(4)}
              </p>
            </div>
            <CheckCircle2 size={22} />
          </div>
          {(detail.pareto_summary ?? []).length ? (
            <details className="compact-disclosure agent-pareto-summary">
              <summary>查看 Pareto / 多候选摘要</summary>
              {(detail.pareto_summary ?? []).map((item) => (
                <p key={item.category}>
                  {item.label}：{item.status === "available" && item.model_id ? <><strong>{modelLabel(item.model_id)}</strong>{item.value == null ? "" : ` · ${item.value.toFixed(4)}`}</> : "证据不足，暂无法给出该候选。"} · {item.reason}
                </p>
              ))}
            </details>
          ) : null}
          <div className="run-final-actions">
            <p>运行已完成，当前最佳模型已保留。完整评估、交付物和审计记录请进入结果页查看。</p>
            <button
              className="primary-button"
              onClick={() => navigate("results")}
            >
              <BarChart3 size={17} />
              查看实验结果
            </button>
          </div>
        </section>
      ) : null}
      {terminal && !best ? (
        <div className="studio-alert warning">
          <AlertTriangle size={18} />
          <div>
            <strong>自主优化没有产生可用结果</strong>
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

function formatDelta(value: number) {
  return `${value >= 0 ? "+" : ""}${value.toFixed(4)}（按指标方向）`;
}
function formatRange(values: unknown[]) {
  return `[${values.map((value) => (value === null ? "不限" : String(value))).join(", ")}]`;
}

function buildProcessSteps(
  detail: AgentSessionDetail,
  running: boolean,
  terminal: boolean,
  hasBest: boolean,
) {
  const hasRound = detail.rounds.length > 0;
  const hasRun = detail.rounds.some((item) => Boolean(item.run_id));
  const hasEvaluation = detail.rounds.some((item) =>
    Boolean(item.candidate_ref),
  );
  const optimized = detail.rounds.length > 1;
  const state = (done: boolean, active: boolean, skipped = false) =>
    skipped
      ? { status: "已跳过", tone: "skipped" }
      : done
        ? { status: "已完成", tone: "completed" }
        : active
          ? { status: "进行中", tone: "running" }
          : { status: "待执行", tone: "pending" };
  return [
    {
      name: "数据预处理",
      ...state(hasRound, !hasRound && running),
      result: hasRound
        ? "数据读取、类型处理与训练输入已准备"
        : "等待 Baseline 启动",
      risk: "",
      next: hasRound ? "进入特征工程" : "建立 Baseline",
    },
    {
      name: "特征工程",
      ...state(hasRun, hasRound && !hasRun),
      result: hasRun ? "使用已确认且锁定的特征语义" : "等待执行方案",
      risk: "Agent 不会自动修改特征语义",
      next: hasRun ? "开始模型训练" : "等待编译",
    },
    {
      name: "模型训练",
      ...state(hasEvaluation, hasRun && !hasEvaluation),
      result: hasEvaluation
        ? `已完成 ${detail.rounds.filter((item) => item.run_id).length} 轮真实训练`
        : "等待模型训练完成",
      risk: "",
      next: hasEvaluation ? "评估候选结果" : "执行当前 Round",
    },
    {
      name: "结果评估",
      ...state(hasEvaluation, hasRun && !hasEvaluation),
      result: hasEvaluation
        ? "已生成主指标、稳定性和资源证据"
        : "等待 Evaluation Artifact",
      risk: hasEvaluation ? "风险会进入晋升判断" : "",
      next: hasEvaluation ? "Agent 判断是否继续" : "等待评估",
    },
    {
      name: "自动优化",
      ...state(terminal, !terminal && hasEvaluation),
      result: terminal
        ? optimized
          ? `已完成 ${detail.rounds.length} 轮迭代`
          : "Baseline 后已停止"
        : optimized
          ? "正在基于上一轮证据继续优化"
          : "正在建立或分析 Baseline",
      risk: "受 Round、Trial、时间和安全边界限制",
      next: terminal ? "准备最终输出" : "生成下一轮候选方案",
    },
    {
      name: "代码生成",
      ...state(false, false, terminal && !hasBest),
      result:
        terminal && hasBest
          ? "最佳模型已就绪，可生成 Python 与 C/C++ Preview"
          : "仅在产生最佳模型后开放",
      risk: "C/C++ 仍为 Preview，不代表生产可用",
      next: terminal && hasBest ? "前往最终输出" : "等待自动优化结束",
    },
  ];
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
