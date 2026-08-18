import { useEffect, useState } from "react";

import type { PageKey } from "../app/App";
import {
  authorizeAgentSession,
  confirmSetupPlan,
  createAgentSession,
  createDraftFromHistory,
  getAgentSession,
  getLLMSettings,
  startConfirmedPlanRun,
} from "../api/client";
import {
  buildAgentSessionPayload,
  validateAgentDraft,
} from "../components/agent/agentSetupDraft";
import { ExperimentLaunchPanel } from "../components/setup/ExperimentLaunchPanel";
import {
  canStartConfirmedPlan,
  executionStatusFromAgentSession,
  runBelongsToConfirmedPlan,
} from "../components/setup/experimentLaunchState";
import { PlanProposalPanel } from "../components/setup/PlanProposalPanel";
import { StepPills } from "../components/StepPills";
import { createSetupSession, invalidatePlan } from "../stores/setupSession";
import {
  experimentLockedMessage,
  isExperimentLocked,
} from "../stores/experimentLock";
import { useWorkflow } from "../stores/useWorkflow";
import { workflowStore } from "../stores/workflowStore";
import type { ExperimentDraft } from "../types/p0";

export function AgentPlanPage({
  navigate,
}: {
  navigate: (page: PageKey) => void;
}) {
  const { setupSession, runStatus, result } = useWorkflow();
  const [confirming, setConfirming] = useState(false);
  const [starting, setStarting] = useState(false);
  const [syncingAgentState, setSyncingAgentState] = useState(false);
  const [agentStateUnavailable, setAgentStateUnavailable] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [agentMode, setAgentMode] = useState<
    "rule_based" | "llm_guided" | "rule_fallback"
  >("rule_based");
  const [agentProvider, setAgentProvider] = useState<string | null>(null);
  const [agentModel, setAgentModel] = useState<string | null>(null);
  const session = setupSession;
  const currentRunStatus = runBelongsToConfirmedPlan(
    session?.confirmedPlanId,
    session?.runId,
    runStatus,
  )
    ? runStatus
    : null;
  const hasCurrentResult = Boolean(result && currentRunStatus);
  const isReadOnly = isExperimentLocked(
    session,
    currentRunStatus,
    hasCurrentResult,
  );
  const hasFinishedCurrentRun =
    session?.executionStatus === "completed" || hasCurrentResult;

  useEffect(() => {
    void getLLMSettings()
      .then((settings) => {
        setAgentMode(settings.agent_mode_effective);
        setAgentProvider(settings.provider_type);
        setAgentModel(settings.model || null);
      })
      .catch(() => {
        setAgentMode("rule_based");
        setAgentProvider(null);
        setAgentModel(null);
      });
  }, []);

  useEffect(() => {
    if (
      !session?.confirmedPlanId ||
      session.executionMode !== "agent_optimization"
    )
      return;
    const agentSessionId = localStorage.getItem("autolab.agent.session_id");
    if (!agentSessionId) return;
    let active = true;
    setAgentStateUnavailable(false);
    setSyncingAgentState(true);
    void getAgentSession(agentSessionId)
      .then((detail) => {
        if (
          !active ||
          detail.session.confirmed_plan_id !== session.confirmedPlanId
        )
          return;
        setAgentMode(detail.session.agent_optimization_mode);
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
          session.runId;
        workflowStore.updateSetupSession({
          executionStatus,
          planStatus,
          runId,
          confirmedPlan: session.confirmedPlan
            ? { ...session.confirmedPlan, status: planStatus }
            : null,
        });
      })
      .catch(() => {
        if (active) {
          setAgentStateUnavailable(true);
          setError("暂时无法同步已有自主优化会话，请先返回运行页刷新状态。");
        }
      })
      .finally(() => {
        if (active) setSyncingAgentState(false);
      });
    return () => {
      active = false;
    };
  }, [session?.confirmedPlanId, session?.executionMode]);

  if (!session?.planPreview)
    return (
      <section className="studio-page core-console-page">
        <StepPills current="plan" navigate={navigate} />
        <header className="studio-page-header">
          <span className="studio-kicker">详细方案</span>
          <h1>尚未生成实验方案</h1>
          <p>请先完成结构化表格实验的数据分析与实验设置。</p>
        </header>
        <button className="primary-button" onClick={() => navigate("feature")}>
          进入实验设计
        </button>
      </section>
    );

  async function confirm() {
    if (!session?.planId || !session.planPreview || isReadOnly) return;
    setConfirming(true);
    setError(null);
    try {
      const confirmed = await confirmSetupPlan(
        session.planId,
        session.planRevision,
      );
      const plan = confirmed.experiment_plan;
      const resources = plan.resource_constraints;
      const draft: ExperimentDraft = {
        experiment_name: plan.experiment_name,
        dataset_id: plan.dataset_id,
        target_column: plan.target_column,
        feature_mode:
          session.fieldDecisions.features &&
          Array.isArray(session.fieldDecisions.features.value) &&
          session.fieldDecisions.features.value.length
            ? "manual"
            : "all_except_target",
        feature_columns: plan.feature_columns,
        group_column: plan.group_column ?? null,
        metric: plan.metric.primary,
        validation_strategy: plan.validation.strategy,
        trial_budget: plan.trial_budget ?? "standard",
        selection_mode: "manual",
        selected_models: plan.models.included.map((model) => model.id),
        flash_limit_enabled: Boolean(resources?.flash_limit_enabled),
        flash_limit_kb: resources?.flash_limit_kb ?? null,
        ram_limit_enabled: Boolean(resources?.ram_limit_enabled),
        ram_limit_kb: resources?.ram_limit_kb ?? null,
        notes: "Setup V2 已确认方案",
      };
      workflowStore.setDraft(draft);
      workflowStore.setPlan(plan);
      workflowStore.setSetupSession({
        ...session,
        planPreview: {
          ...session.planPreview,
          status: "confirmed",
          capability_check: confirmed.capability_check,
        },
        planStatus: confirmed.status,
        capabilityCheck: confirmed.capability_check,
        confirmedPlan: confirmed,
        confirmedPlanId: confirmed.plan_id,
        confirmationStatus: "confirmed",
        currentStage: "confirmation",
      });
    } catch (value) {
      setError(message(value));
    } finally {
      setConfirming(false);
    }
  }

  async function runOnce() {
    if (!session?.confirmedPlan || !session.confirmedPlanId || starting) return;
    setStarting(true);
    setError(null);
    const confirmed = session.confirmedPlan;
    workflowStore.updateSetupSession({
      executionStatus: "starting",
      planStatus: "running",
    });
    workflowStore.setRunStatus({
      experiment_id: confirmed.experiment_plan.experiment_name,
      status: "running",
      current_stage: "starting_run",
      current_model: null,
      completed_models: [],
      failed_models: [],
      log_lines: ["已提交确认方案，正在运行当前方案。"],
      plan_id: confirmed.plan_id,
      plan_revision: confirmed.revision,
      control_mode: confirmed.experiment_control.mode,
      confirmed_at: confirmed.confirmed_at,
    });
    navigate("run");
    try {
      const status = await startConfirmedPlanRun(confirmed.plan_id);
      workflowStore.setRunStatus(status);
      workflowStore.updateSetupSession({
        runId: status.run_id ?? null,
        executionStatus:
          status.status === "queued" ? "starting" : status.status,
        planStatus:
          status.status === "completed"
            ? "completed"
            : status.status === "failed"
              ? "failed"
              : "running",
      });
    } catch (value) {
      const text = message(value);
      setError(text);
      workflowStore.setRunStatus({
        experiment_id: confirmed.experiment_plan.experiment_name,
        status: "failed",
        current_stage: "start_failed",
        current_model: null,
        completed_models: [],
        failed_models: [],
        log_lines: [text],
        plan_id: confirmed.plan_id,
        plan_revision: confirmed.revision,
        control_mode: confirmed.experiment_control.mode,
        confirmed_at: confirmed.confirmed_at,
      });
      workflowStore.updateSetupSession({
        executionStatus: "failed",
        planStatus: "failed",
      });
    } finally {
      setStarting(false);
    }
  }

  async function startOptimization() {
    if (
      !session?.confirmedPlan ||
      starting ||
      syncingAgentState ||
      agentStateUnavailable
    )
      return;
    if (!canStartConfirmedPlan(session.executionStatus)) {
      setError(
        "当前方案已经进入执行流程，不能重复创建自主优化授权。请返回运行页查看进度或结果。",
      );
      return;
    }
    setStarting(true);
    setError(null);
    try {
      const budgetErrors = validateAgentDraft(session.agentOptimizationDraft);
      if (budgetErrors.length) throw new Error(budgetErrors.join(" "));
      const created = await createAgentSession(
        buildAgentSessionPayload(
          session.confirmedPlan,
          session.agentOptimizationDraft,
        ),
      );
      const authorized = await authorizeAgentSession(created.session_id);
      localStorage.setItem("autolab.agent.session_id", authorized.session_id);
      workflowStore.updateSetupSession({
        executionStatus: "starting",
        planStatus: "running",
      });
      navigate("run");
    } catch (value) {
      setError(message(value));
    } finally {
      setStarting(false);
    }
  }

  async function createNewDraft() {
    if (!session?.runId) {
      workflowStore.reset();
      navigate("home");
      return;
    }
    setStarting(true);
    setError(null);
    try {
      const response = await createDraftFromHistory(session.runId);
      const next = {
        ...createSetupSession(response.dataset, response.review),
        controlMode: response.preview.control_mode,
        fieldDecisions: response.preview.decisions,
        planPreview: response.preview,
        planId: response.preview.plan_id,
        planRevision: response.preview.revision,
        planStatus: response.preview.status,
        capabilityCheck: response.preview.capability_check,
        confirmationStatus: "ready" as const,
        currentStage: "settings" as const,
      };
      workflowStore.setDataset(response.dataset);
      workflowStore.setSetupSession(next);
      navigate("feature");
    } catch (value) {
      setError(message(value));
    } finally {
      setStarting(false);
    }
  }

  return (
    <section className="studio-page plan-studio-page core-console-page">
      <StepPills current="plan" navigate={navigate} />
      <header className="studio-page-header plan-page-header">
        <span className="studio-kicker">详细方案</span>
        <h1>检查并确认实验方案</h1>
        <p>
          首先核对实验摘要与执行条件；字段来源和能力检查保留为辅助证据，确认不会立即启动运行。
        </p>
      </header>
      <section className="agent-mode-strip plan-mode-strip" aria-label="当前 Agent 优化模式">
        <div>
          <strong>
            当前优化模式：
            {agentMode === "llm_guided"
              ? "DeepSeek 辅助自动优化"
              : agentMode === "rule_fallback"
                ? "规则自动优化（DeepSeek 不可用，已回退）"
                : "规则自动优化"}
          </strong>
          <p>
            {agentMode === "llm_guided"
              ? "运行过程中调用 DeepSeek 生成候选建议；建议通过安全检查和执行能力检查后，才可能被 Agent 自动采纳。"
              : "使用 AutoLab 内置规则进行自动优化，不调用 DeepSeek。"}
          </p>
        </div>
        {agentMode === "llm_guided" ? (
          <small>
            Provider / Model：{agentProvider ?? "未记录"} / {agentModel ?? "未记录"}
          </small>
        ) : null}
      </section>
      {isReadOnly ? (
        <div className="studio-alert warning" role="status">
          <div>
            <strong>方案已锁定为只读</strong>
            <p>{experimentLockedMessage}</p>
            <div className="studio-actions">
              <button
                className="primary-button"
                type="button"
                disabled={starting}
                onClick={() => void createNewDraft()}
              >
                {session.runId
                  ? "基于当前方案创建新实验"
                  : "返回实验中心创建新任务"}
              </button>
              <button
                className="secondary-button"
                type="button"
                onClick={() =>
                  navigate(hasFinishedCurrentRun ? "results" : "run")
                }
              >
                {hasFinishedCurrentRun
                  ? "查看结果与复现证据"
                  : "返回运行页继续"}
              </button>
            </div>
          </div>
        </div>
      ) : null}
      <PlanProposalPanel
        preview={session.planPreview}
        revision={session.planRevision}
        confirmedPlan={session.confirmedPlan}
        confirming={confirming}
        error={error}
        executionMode={session.executionMode}
        agentDraft={session.agentOptimizationDraft}
        readOnly={isReadOnly}
        onBack={() => {
          if (!isReadOnly) {
            workflowStore.setSetupSession({
              ...invalidatePlan(session),
              currentStage: "settings",
            });
            navigate("feature");
          }
        }}
        onConfirm={() => void confirm()}
      />
      {session.confirmedPlan && !isReadOnly ? (
        <ExperimentLaunchPanel
          confirmedPlan={session.confirmedPlan}
          executionMode={session.executionMode}
          executionStatus={session.executionStatus}
          starting={starting}
          syncing={syncingAgentState}
          stateUnavailable={agentStateUnavailable}
          onStart={() => void runOnce()}
          onOptimize={() => void startOptimization()}
          onViewRun={() => navigate("run")}
          onViewResults={() => navigate("results")}
        />
      ) : null}
    </section>
  );
}

function message(value: unknown) {
  return value instanceof Error ? value.message : "操作失败，请重试。";
}
