import { AlertTriangle, BarChart3, Bot, Clock3, FileText, RefreshCcw } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

import type { PageKey } from "../../app/App";
import { getAgentSession, getRunStatus, getRunSummary, runAgentRound, runAgentSession } from "../../api/client";
import { workflowStore } from "../../stores/workflowStore";
import type { AgentSessionDetail, ExperimentRunStatus } from "../../types/p0";
import {
  actorLabel,
  agentElapsedSeconds,
  agentActionLabel,
  agentStatusLabel,
  decisionReasonLabel,
  roundEndReasonLabel,
  stopReasonLabel,
} from "../agent/agentPresentation";
import { metricLabel, modelLabel, runStageLabel } from "../presentation/displayLabels";
import { executionStatusFromAgentSession } from "../setup/experimentLaunchState";
import { StepPills } from "../StepPills";

const storageKey = "autolab.agent.session_id";
const terminalStatuses = ["completed", "failed", "cancelled"];

export function AgentRunWorkspace({ navigate }: { navigate: (page: PageKey) => void }) {
  const [detail, setDetail] = useState<AgentSessionDetail | null>(null);
  const [roundRuns, setRoundRuns] = useState<Record<string, ExperimentRunStatus>>({});
  const [selectedRoundId, setSelectedRoundId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [logError, setLogError] = useState<string | null>(null);
  const [clock, setClock] = useState(Date.now());
  const autoStarted = useRef(false);
  const localExecutionStartedAt = useRef<number | null>(null);

  useEffect(() => {
    const sessionId = localStorage.getItem(storageKey);
    if (!sessionId) {
      setError("未找到自主优化会话，请返回详细方案重新确认运行方式。");
      setLoading(false);
      return;
    }
    void getAgentSession(sessionId)
      .then(setDetail)
      .catch(() => setError("自主优化状态暂时无法读取，请稍后重试。"))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!detail) return;
    const setupSession = workflowStore.getSnapshot().setupSession;
    if (!setupSession || setupSession.confirmedPlanId !== detail.session.confirmed_plan_id) return;
    const executionStatus = executionStatusFromAgentSession(detail.session.status);
    const planStatus = executionStatus === "completed" ? "completed" : executionStatus === "failed" ? "failed" : "running";
    const runId = detail.session.current_best_ref?.run_id
      ?? [...detail.rounds].reverse().find((round) => round.run_id)?.run_id
      ?? setupSession.runId;
    workflowStore.updateSetupSession({
      executionStatus,
      planStatus,
      runId,
      confirmedPlan: setupSession.confirmedPlan
        ? { ...setupSession.confirmedPlan, status: planStatus }
        : null,
    });
  }, [detail?.session.session_version, detail?.session.status]);

  useEffect(() => {
    if (!detail || terminalStatuses.includes(detail.session.status) || autoStarted.current) return;
    autoStarted.current = true;
    void executeAutomatically(detail);
  }, [detail?.session.session_id]);

  useEffect(() => {
    if (!detail || terminalStatuses.includes(detail.session.status)) return;
    const timer = window.setInterval(() => setClock(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [detail?.session.status]);

  useEffect(() => {
    const completedRounds = (detail?.rounds ?? []).filter((round) => round.run_id);
    if (!completedRounds.length) return;
    let active = true;
    setLogError(null);
    void Promise.allSettled(completedRounds.map(async (round) => [round.round_id, await getRunStatus(round.run_id!)] as const)).then((results) => {
      if (!active) return;
      const loaded: Record<string, ExperimentRunStatus> = {};
      for (const result of results) if (result.status === "fulfilled") loaded[result.value[0]] = result.value[1];
      setRoundRuns((current) => ({ ...current, ...loaded }));
      if (results.some((result) => result.status === "rejected")) setLogError("部分轮次日志暂时无法读取，可刷新页面后重试。");
      setSelectedRoundId((current) => current ?? completedRounds[completedRounds.length - 1].round_id);
    });
    return () => { active = false; };
  }, [detail?.rounds]);

  async function publishBest(latest: AgentSessionDetail) {
    const runId = latest.session.current_best_ref?.run_id;
    if (!runId) return;
    const [status, summary] = await Promise.all([getRunStatus(runId), getRunSummary(runId)]);
    workflowStore.setRunStatus(status);
    workflowStore.setSummary(summary);
    workflowStore.updateSetupSession({
      runId,
      executionStatus: latest.session.status === "completed" ? "completed" : "failed",
      planStatus: latest.session.status === "completed" ? "completed" : "failed",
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
    if (localExecutionStartedAt.current === null) localExecutionStartedAt.current = Date.now();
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
      while (latest.session.budget_consumption.rounds_used < limit && !terminalStatuses.includes(latest.session.status)) {
        latest = await runAgentRound(latest.session.session_id);
        setDetail(latest);
      }
      await finishRecoverableSession(latest);
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : "自主优化执行未完成。";
      if (message.includes("NO_VALID_ACTION") || message.includes("DUPLICATE_ACTION")) {
        try {
          await finishRecoverableSession(latest);
          return;
        } catch { /* 使用下方统一错误恢复 */ }
      }
      try {
        const refreshed = await getAgentSession(latest.session.session_id);
        setDetail(refreshed);
        if (terminalStatuses.includes(refreshed.session.status)) {
          setError(null);
          await publishBest(refreshed);
          return;
        }
      } catch { /* 保留最后一次可见进度 */ }
      setError(message.includes("DUPLICATE_ACTION")
        ? "检测到历史优化动作冲突，系统没有重复执行该动作，但会话状态暂时无法自动收敛。请重新同步状态。"
        : message);
    } finally {
      setRunning(false);
    }
  }

  function retry() {
    if (!detail || running) return;
    void executeAutomatically(detail);
  }

  if (loading) return <section className="studio-page"><StepPills current="run" navigate={navigate}/><div className="studio-panel loading-state"><RefreshCcw size={18}/><strong>正在加载自主优化状态…</strong></div></section>;
  if (!detail) return <section className="studio-page"><StepPills current="run" navigate={navigate}/><div className="studio-alert danger" role="alert">{error}</div><button className="secondary-button" onClick={() => navigate("plan")}>返回详细方案</button></section>;

  const session = detail.session;
  const terminal = terminalStatuses.includes(session.status);
  const failed = session.status === "failed" || session.status === "cancelled";
  const waiting = ["authorized", "authorized_waiting_start"].includes(session.status);
  const best = session.current_best_ref;
  const primaryObjective = session.goal.objectives.find((objective) => objective.priority === "primary") ?? session.goal.objectives[0];
  const latestRound = detail.rounds.length ? detail.rounds[detail.rounds.length - 1] : null;
  const selectedRound = detail.rounds.find((round) => round.round_id === selectedRoundId) ?? latestRound;
  const selectedRun = selectedRound ? roundRuns[selectedRound.round_id] : undefined;
  const selectedAction = selectedRound ? detail.actions.find((action) => action.round_id === selectedRound.round_id) : undefined;
  const latestAction = latestRound ? detail.actions.find((action) => action.round_id === latestRound.round_id) : undefined;
  const elapsedSeconds = agentElapsedSeconds(session.started_at, session.ended_at, localExecutionStartedAt.current, clock);
  const activeRound = terminal ? session.budget_consumption.rounds_used : Math.min(session.budget_consumption.rounds_used + 1, session.authorization.budget_grant.max_rounds);

  return <section className="studio-page agent-run-workspace">
    <StepPills current="run" navigate={navigate}/>
    <header className="studio-page-header"><span className="studio-kicker">自主优化运行</span><h1>{terminal ? "自主优化已结束" : waiting ? "授权完成，正在自动启动" : "自主优化正在执行"}</h1><p>Agent 会在授权范围内连续完成实验和决策，满足停止条件后自动结束，无需人工逐轮确认。</p></header>

    {error ? <div className="studio-alert danger" role="alert"><strong>自主优化暂时无法继续</strong><p>{error}</p><button className="secondary-button compact" disabled={running} onClick={retry}><RefreshCcw size={15}/>重新同步并继续</button></div> : null}

    <section className={`studio-panel run-hero-panel agent-run-hero ${failed ? "danger" : terminal ? "success" : ""}`} aria-live="polite">
      <div><span className="studio-kicker">{agentStatusLabel(session.status)}</span><h2>{terminal ? stopReasonLabel(session.stop_resolution?.primary_reason) : `正在执行第 ${activeRound} 轮优化`}</h2><p>会话编号：{session.session_id}</p></div>
      <div className="run-live-facts"><Clock3 size={18}/><strong>{terminal ? `总用时 ${formatDuration(elapsedSeconds)}` : `已运行 ${formatDuration(elapsedSeconds)}`}</strong>{running && !terminal ? <span className="inline-status"><RefreshCcw size={14}/> 正在执行</span> : null}</div>
    </section>

    <section className="studio-panel agent-progress-panel">
      <div className="studio-section-heading"><div><span className="studio-kicker">运行概览</span><h2>优化目标与实时进度</h2></div><span className="studio-status-pill">{primaryObjective ? metricLabel(primaryObjective.metric) : "评价指标"}</span></div>
      <div className="studio-metric-strip agent-run-metrics">
        <Metric label="优化轮次" value={`${session.budget_consumption.rounds_used} / ${session.authorization.budget_grant.max_rounds}`}/>
        <Metric label="试验次数" value={`${session.budget_consumption.trials_used} / ${session.authorization.budget_grant.max_total_trials}`}/>
        <Metric label="累计训练时间" value={`${session.budget_consumption.runtime_minutes.toFixed(2)} 分钟`}/>
        <Metric label="目标值" value={objectiveTarget(primaryObjective)}/>
        <Metric label="基线表现" value={session.baseline_ref ? session.baseline_ref.primary_score.toFixed(4) : "尚未建立"}/>
        <Metric label="当前最佳模型" value={best ? modelLabel(best.model_id) : "尚未产生"}/>
        <Metric label="当前最佳指标" value={best ? best.primary_score.toFixed(4) : "尚未产生"}/>
      </div>
      <p className="studio-note">页面只展示后端返回的真实 Round、Trial 和验证指标；单轮执行期间不模拟 Fold 百分比。</p>
    </section>

    <section className="studio-panel agent-current-round">
      <div className="studio-section-heading"><div><span className="studio-kicker">当前 / 最近一轮</span><h2>{latestRound ? `第 ${latestRound.round_number} 轮执行情况` : "正在准备首轮实验"}</h2></div>{running && !terminal ? <span className="inline-status"><RefreshCcw size={14}/> 本轮处理中</span> : null}</div>
      {latestRound ? <div className="run-source-grid agent-round-facts">
        <Metric label="本轮目标" value={latestRound.round_objective}/>
        <Metric label="Agent动作" value={latestAction ? agentActionLabel(latestAction.action_type) : "正在生成"}/>
        <Metric label="执行阶段" value={roundRuns[latestRound.round_id] ? runStageLabel(roundRuns[latestRound.round_id].current_stage) : roundStatusLabel(latestRound.status)}/>
        <Metric label="本轮结果" value={roundEndReasonLabel(latestRound.end_reason)}/>
        <Metric label="候选表现" value={latestRound.candidate_ref ? `${modelLabel(latestRound.candidate_ref.model_id)} · ${latestRound.candidate_ref.primary_score.toFixed(4)}` : "等待本轮完成"}/>
      </div> : <div className="agent-empty-state"><Bot size={22}/><p>Agent 正在建立首轮候选方案，完成后会显示真实执行信息。</p></div>}
    </section>

    <section className="studio-panel agent-run-logs">
      <div className="studio-section-heading"><div><span className="studio-kicker">真实运行记录</span><h2>分轮训练日志</h2></div><FileText size={20}/></div>
      {detail.rounds.some((round) => round.run_id) ? <>
        <div className="agent-round-tabs" role="tablist" aria-label="选择优化轮次日志">{detail.rounds.filter((round) => round.run_id).map((round) => <button key={round.round_id} type="button" role="tab" aria-selected={selectedRound?.round_id === round.round_id} className={selectedRound?.round_id === round.round_id ? "active" : ""} onClick={() => setSelectedRoundId(round.round_id)}>第 {round.round_number} 轮</button>)}</div>
        <div className="agent-log-summary"><span>动作：<strong>{selectedAction ? agentActionLabel(selectedAction.action_type) : "建立执行方案"}</strong></span><span>阶段：<strong>{selectedRun ? runStageLabel(selectedRun.current_stage) : "正在读取"}</strong></span><span>成功模型：<strong>{selectedRun?.completed_models.length ?? 0}</strong></span><span>失败模型：<strong>{selectedRun?.failed_models.length ?? 0}</strong></span></div>
        {logError ? <div className="studio-alert warning" role="status">{logError}</div> : null}
        <pre className="log-block">{selectedRun?.log_lines.length ? selectedRun.log_lines.join("\n") : selectedRun ? "本轮没有保存训练日志。" : "正在读取本轮真实运行日志…"}</pre>
      </> : <div className="agent-empty-state"><FileText size={22}/><p>{running ? "首轮完成后将在这里显示真实训练日志。" : "该会话尚未产生训练日志。"}</p></div>}
    </section>

    <section className="studio-panel">
      <div className="studio-section-heading"><div><span className="studio-kicker">优化策略</span><h2>Agent决策记录</h2></div><Bot size={20}/></div>
      {detail.lineage.length ? <div className="agent-decision-feed">{detail.lineage.slice(-12).map((event) => <article key={event.lineage_event_id}><strong>{decisionReasonLabel(event.reason_code)}</strong><p>{event.reason}</p><small>{actorLabel(event.actor_type)} · {new Date(event.timestamp).toLocaleString("zh-CN", { hour12: false })}</small></article>)}</div> : <div className="agent-empty-state"><Bot size={22}/><p>Agent 正在初始化，决策产生后会自动记录原因和结果。</p></div>}
    </section>

    <details className="studio-panel agent-technical-details"><summary>预算与技术信息</summary><div className="run-source-grid"><Metric label="新一轮启动时间预算" value={`${session.authorization.budget_grant.max_runtime_minutes} 分钟`}/><Metric label="最大优化轮次" value={session.authorization.budget_grant.max_rounds}/><Metric label="最大试验次数" value={session.authorization.budget_grant.max_total_trials}/><Metric label="最小有效提升" value={session.goal.minimum_primary_delta.toFixed(4)}/><Metric label="验证指标" value={primaryObjective ? metricLabel(primaryObjective.metric) : "未保存"}/></div></details>

    {terminal && best ? <div className="studio-actions end"><button className="primary-button large" onClick={() => navigate("results")}><BarChart3 size={18}/>查看最终结果</button></div> : null}
    {terminal && !best ? <div className="studio-alert warning"><AlertTriangle size={18}/><div><strong>自主优化没有产生可用结果</strong><p>请查看本页运行日志和停止原因，再返回实验设计调整配置。</p></div></div> : null}
  </section>;
}

function Metric({ label, value }: { label: string; value: string | number }) { return <div className="studio-metric"><span>{label}</span><strong>{value}</strong></div>; }

function objectiveTarget(objective?: { operator: string; target_value: number | null }) {
  if (!objective || objective.target_value == null) return "持续优化";
  return `${objective.operator === "<=" ? "≤" : "≥"} ${objective.target_value}`;
}

function roundStatusLabel(status: string) {
  return ({ ready: "等待执行", running: "训练中", analyzing: "结果分析中", completed: "已完成", failed: "执行失败" } as Record<string, string>)[status] ?? "状态同步中";
}

function formatDuration(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const rest = seconds % 60;
  return hours ? `${hours}小时 ${minutes}分 ${rest}秒` : minutes ? `${minutes}分 ${rest}秒` : `${rest}秒`;
}
