import { useEffect, useState } from "react";

import type { PageKey } from "../app/App";
import { confirmSetupPlan, createPlanPreviewV2, getSetupPlanState, previewDataset, reviewDataset, startConfirmedPlanRun } from "../api/client";
import { DataAnalysisPanel } from "../components/setup/DataAnalysisPanel";
import { ExperimentSettingsPanel } from "../components/setup/ExperimentSettingsPanel";
import { ExperimentLaunchPanel } from "../components/setup/ExperimentLaunchPanel";
import { PlanProposalPanel } from "../components/setup/PlanProposalPanel";
import { formatUserFacingError } from "../components/presentation/userFacingError";
import { validateAgentDraft } from "../components/agent/agentSetupDraft";
import { StepPills } from "../components/StepPills";
import { createSetupSession, invalidatePlan, userDecision } from "../stores/setupSession";
import { experimentLockedMessage, isExperimentLocked } from "../stores/experimentLock";
import { useWorkflow } from "../stores/useWorkflow";
import { workflowStore } from "../stores/workflowStore";
import type { ExperimentDraft } from "../types/p0";
import type { ControlMode, DecisionField, ExperimentControl, FieldDecision, SetupSession } from "../types/setupV2";

type Props = { navigate: (page: PageKey) => void };

function defaultExperimentName(filename?: string) {
  const source = filename?.replace(/\.[^.]+$/, "") || "feature_table";
  return `${source}_${new Date().toISOString().slice(0, 10).replace(/-/g, "")}`;
}

export function FeatureExperimentPage({ navigate }: Props) {
  const { dataset, setupSession, runStatus, result } = useWorkflow();
  const [isUploading, setIsUploading] = useState(false);
  const [isReviewing, setIsReviewing] = useState(false);
  const [isPlanning, setIsPlanning] = useState(false);
  const [isConfirming, setIsConfirming] = useState(false);
  const [confirmationError, setConfirmationError] = useState<string | null>(null);
  const [isStartingRun, setIsStartingRun] = useState(false);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [experimentName, setExperimentName] = useState(defaultExperimentName(dataset?.filename));
  const session = setupSession;
  const isReadOnly = isExperimentLocked(session, runStatus, Boolean(result));

  useEffect(() => {
    const planId = session?.planId;
    if (!planId) return;
    let active = true;
    void getSetupPlanState(planId).then((remote) => {
      if (!active) return;
      const current = workflowStore.getSnapshot().setupSession;
      if (!current || current.planId !== planId) return;
      workflowStore.setSetupSession({
        ...current,
        planPreview: remote.preview,
        planRevision: remote.revision,
        planStatus: remote.status,
        capabilityCheck: remote.preview.capability_check,
        confirmedPlan: remote.confirmed_plan,
        confirmedPlanId: remote.confirmed_plan?.plan_id ?? null,
        confirmationStatus: ["confirmed", "running", "completed", "failed"].includes(remote.status) ? "confirmed" : remote.status === "draft" ? "ready" : "draft",
        executionStatus: remote.status === "running" ? "running" : remote.status === "completed" ? "completed" : remote.status === "failed" ? "failed" : current.executionStatus
      });
    }).catch(() => {
      // Keep the locally persisted snapshot available when the backend cannot be reached.
    });
    return () => { active = false; };
  }, [session?.planId]);

  async function handleFile(file: File) {
    if (isReadOnly) return;
    setAnalysisError(null);
    setSettingsError(null);
    setIsUploading(true);
    try {
      const summary = await previewDataset(file);
      workflowStore.setDataset(summary);
      workflowStore.setSetupSession(createSetupSession(summary, null));
      setExperimentName(defaultExperimentName(summary.filename));
      await analyze(summary.dataset_id, summary);
    } catch (error) {
      setAnalysisError(formatUserFacingError(error, "数据文件读取失败，请检查文件格式、表头和内容后重试。"));
    } finally {
      setIsUploading(false);
    }
  }

  async function analyze(datasetId = dataset?.dataset_id, sourceDataset = dataset) {
    if (!datasetId || !sourceDataset) return;
    setAnalysisError(null);
    setIsReviewing(true);
    try {
      const review = await reviewDataset(datasetId);
      const current = workflowStore.getSnapshot().setupSession;
      workflowStore.setSetupSession(current && current.dataset.dataset_id === datasetId
        ? { ...current, aiReview: review, currentStage: "analysis" }
        : createSetupSession(sourceDataset, review));
    } catch (error) {
      setAnalysisError(formatUserFacingError(error, "数据分析未完成，请保留当前数据并重新分析。"));
    } finally {
      setIsReviewing(false);
    }
  }

  function setSession(next: SetupSession) {
    workflowStore.setSetupSession(next);
  }

  function updateDecision(field: DecisionField, value: unknown, reason: string) {
    if (!session || isReadOnly) return;
    const decisions = { ...session.fieldDecisions };
    if (value === undefined) delete decisions[field];
    else decisions[field] = userDecision(value, reason, true);
    if (field === "group") delete decisions.validation;
    if (field === "target") {
      delete decisions.task_type;
      delete decisions.positive_class;
      delete decisions.metric;
      delete decisions.validation;
      delete decisions.models;
    }
    if (field === "task_type") {
      delete decisions.positive_class;
      delete decisions.metric;
      delete decisions.validation;
      delete decisions.models;
    }
    const semanticConfirmation = {
      target: field === "target" ? decisions.target ?? null : session.semanticConfirmation.target,
      group: field === "group" ? decisions.group ?? null : session.semanticConfirmation.group
    };
    setSession(invalidatePlan({
      ...session,
      fieldDecisions: decisions,
      semanticConfirmation,
      agentOptimizationDraft: { ...session.agentOptimizationDraft, authorizationConfirmed: true },
    }));
    setSettingsError(null);
  }

  function updateControlMode(mode: ControlMode) {
    if (!session || isReadOnly) return;
    const decisions = { ...session.fieldDecisions };
    if (mode === "ai_auto") {
      delete decisions.metric;
      delete decisions.validation;
      delete decisions.models;
      delete decisions.search_budget;
    }
    setSession(invalidatePlan({
      ...session,
      controlMode: mode,
      fieldDecisions: decisions,
      agentOptimizationDraft: { ...session.agentOptimizationDraft, authorizationConfirmed: true },
    }));
    setSettingsError(null);
  }

  async function generatePlan() {
    if (isReadOnly) {
      setSettingsError(experimentLockedMessage);
      return;
    }
    if (!session?.aiReview) {
      setSettingsError("数据分析结果缺失，请返回上一步重新分析。");
      return;
    }
    const decisions = { ...session.fieldDecisions };
    if (decisions.resource_constraints) {
      decisions.resource_constraints = {
        ...decisions.resource_constraints,
        value: {
          ...(decisions.resource_constraints.value as Record<string, unknown>),
          ram_limit_enabled: false,
          ram_limit_kb: null
        }
      };
    }
    if (!decisions.target) {
      setSettingsError("请先确认目标变量。");
      return;
    }
    const groupRequired = session.aiReview.questions.some((question) => question.question_code === "CONFIRM_GROUP");
    if (groupRequired && !Object.prototype.hasOwnProperty.call(decisions, "group")) {
      setSettingsError("检测到疑似受试者标识字段，请确认是否用于分组验证。");
      return;
    }
    const selectedTask = String(decisions.task_type?.value ?? session.aiReview.dataset_facts.task_type);
    const positiveRequired = selectedTask === "binary_classification";
    if (positiveRequired && !decisions.positive_class) {
      setSettingsError("请确认二分类任务的正类。");
      return;
    }
    if (decisions.models && Array.isArray(decisions.models.value) && decisions.models.value.length === 0) {
      setSettingsError("当前未选择任何模型。请至少选择一个可用模型，或点击“恢复默认”交由系统选择。");
      return;
    }
    if (session.executionMode === "agent_optimization") {
      const budgetErrors = validateAgentDraft(session.agentOptimizationDraft);
      if (budgetErrors.length) {
        setSettingsError(budgetErrors.join(" "));
        return;
      }
      if (!session.agentOptimizationDraft.mutableFields.length) {
        setSettingsError("自主优化至少需要授权一项可调整范围。");
        return;
      }
      if (!session.agentOptimizationDraft.authorizationConfirmed) {
        setSettingsError("请在高级设置中确认自主优化目标和授权范围；确认不会立即运行。");
        window.setTimeout(() => document.getElementById("agent-authorization-confirmation")?.scrollIntoView({ behavior: "smooth", block: "center" }), 0);
        return;
      }
    }
    if (session.controlMode === "expert") {
      const missing = (["metric", "validation", "models", "search_budget"] as DecisionField[]).filter((field) => !decisions[field]);
      if (missing.length) {
        setSettingsError("专家配置需要完整设置评价指标、验证策略、模型范围和搜索预算。");
        return;
      }
    }

    setSettingsError(null);
    setIsPlanning(true);
    try {
      const preview = await createPlanPreviewV2({
        dataset_id: session.dataset.dataset_id,
        review: session.aiReview,
        control: buildControl(session.controlMode, decisions),
        field_decisions: decisions,
        experiment_name: experimentName.trim() || defaultExperimentName(session.dataset.filename),
        plan_id: session.planId,
        previous_revision: session.planId ? session.planRevision : null
      });
      setSession({
        ...session,
        fieldDecisions: decisions,
        planPreview: preview,
        planId: preview.plan_id,
        planRevision: preview.revision,
        planStatus: preview.status,
        capabilityCheck: preview.capability_check,
        confirmedPlan: null,
        confirmedPlanId: null,
        confirmationStatus: "ready",
        currentStage: "settings"
      });
      workflowStore.setPlan(preview.plan);
      navigate("plan");
    } catch (error) {
      setSettingsError(formatUserFacingError(error, "实验方案生成失败，请检查配置后重试。"));
    } finally {
      setIsPlanning(false);
    }
  }

  async function confirmPlan() {
    if (!session?.planPreview || !session.planPreview.constraint_valid || !session.planId) return;
    setConfirmationError(null);
    setIsConfirming(true);
    try {
      const confirmed = await confirmSetupPlan(session.planId, session.planRevision);
    const plan = session.planPreview.plan;
    const resources = plan.resource_constraints ?? { flash_limit_enabled: false, flash_limit_kb: null, ram_limit_enabled: false, ram_limit_kb: null };
    const draft: ExperimentDraft = {
      experiment_name: plan.experiment_name,
      dataset_id: plan.dataset_id,
      target_column: plan.target_column,
      feature_mode: "manual",
      feature_columns: plan.feature_columns,
      group_column: plan.group_column ?? null,
      positive_label: plan.task.positive_label ?? null,
      metric: plan.metric.primary,
      validation_strategy: plan.validation.strategy,
      trial_budget: plan.trial_budget ?? "standard",
      selection_mode: "manual",
      selected_models: plan.models.included.map((model) => model.id),
      flash_limit_enabled: resources.flash_limit_enabled,
      flash_limit_kb: resources.flash_limit_kb,
      ram_limit_enabled: resources.ram_limit_enabled,
      ram_limit_kb: resources.ram_limit_kb,
      notes: "Setup V2 已确认方案"
    };
    workflowStore.setDraft(draft);
    workflowStore.setPlan(plan);
      workflowStore.setSetupSession({
        ...session,
        planPreview: { ...session.planPreview, status: "confirmed", capability_check: confirmed.capability_check },
        planStatus: confirmed.status,
        capabilityCheck: confirmed.capability_check,
        confirmedPlan: confirmed,
        confirmedPlanId: confirmed.plan_id,
        confirmationStatus: "confirmed",
        currentStage: "confirmation"
      });
    } catch (error) {
      setConfirmationError(formatUserFacingError(error, "实验方案确认失败，请返回设置检查约束后重试。"));
    } finally {
      setIsConfirming(false);
    }
  }

  async function startConfirmedExperiment() {
    if (!session?.confirmedPlanId || !session.confirmedPlan || isStartingRun) return;
    setIsStartingRun(true);
    const confirmed = session.confirmedPlan;
    workflowStore.updateSetupSession({ executionStatus: "starting", planStatus: "running" });
    workflowStore.setRunStatus({
      experiment_id: confirmed.experiment_plan.experiment_name,
      status: "running",
      current_stage: "starting_run",
      current_model: null,
      completed_models: [],
      failed_models: [],
      log_lines: ["已提交确认方案，正在启动实验。"],
      plan_id: confirmed.plan_id,
      plan_revision: confirmed.revision,
      control_mode: confirmed.experiment_control.mode,
      confirmed_at: confirmed.confirmed_at
    });
    navigate("run");
    try {
      const status = await startConfirmedPlanRun(confirmed.plan_id);
      workflowStore.setRunStatus(status);
      workflowStore.updateSetupSession({
        runId: status.run_id ?? null,
        executionStatus: status.status === "queued" ? "starting" : status.status,
        planStatus: status.status === "completed" ? "completed" : status.status === "failed" ? "failed" : "running"
      });
    } catch (error) {
      const message = formatUserFacingError(error, "实验启动失败，请返回方案确认页重试。");
      workflowStore.setRunStatus({
        experiment_id: confirmed.experiment_plan.experiment_name,
        status: "failed",
        current_stage: "start_failed",
        current_model: null,
        completed_models: [],
        failed_models: [],
        log_lines: [message],
        plan_id: confirmed.plan_id,
        plan_revision: confirmed.revision,
        control_mode: confirmed.experiment_control.mode,
        confirmed_at: confirmed.confirmed_at
      });
      workflowStore.updateSetupSession({ executionStatus: "failed", planStatus: "failed" });
    } finally {
      setIsStartingRun(false);
    }
  }

  return (
    <section className="studio-page setup-v2-page core-console-page">
      <StepPills current="feature" navigate={navigate} />
      <header className="studio-page-header setup-v2-header">
        <span className="studio-kicker">AutoLab · 实验配置</span>
        <h1>结构化表格实验设计</h1>
        <p>上传表格数据，设置目标字段和验证方式，由 Agent 自动完成模型验证与优化。</p>
      </header>
      {isReadOnly ? <div className="studio-alert warning" role="status"><div><strong>设置和方案已锁定</strong><p>{experimentLockedMessage}</p></div></div> : null}
      <fieldset className="setup-readonly-fieldset" disabled={isReadOnly} aria-disabled={isReadOnly}><div id="data-analysis"><DataAnalysisPanel dataset={dataset} review={session?.aiReview ?? null} loading={isReviewing} uploading={isUploading} error={analysisError} onFile={(file) => void handleFile(file)} onRetry={() => void analyze()} /></div></fieldset>

      {session?.aiReview ? <div id="experiment-settings"><ExperimentSettingsPanel dataset={session.dataset} review={session.aiReview} controlMode={session.controlMode} decisions={session.fieldDecisions} experimentName={experimentName} error={settingsError} loading={isPlanning} executionMode={session.executionMode} agentDraft={session.agentOptimizationDraft} readOnly={isReadOnly} onControlMode={updateControlMode} onDecision={updateDecision} onExecutionMode={(executionMode) => { if (!isReadOnly) setSession({ ...session, executionMode }); }} onAgentDraft={(agentOptimizationDraft) => { if (!isReadOnly) setSession({ ...session, agentOptimizationDraft }); }} onExperimentName={(value) => { if (!isReadOnly) { setExperimentName(value); setSession(invalidatePlan(session)); } }} onGenerate={() => void generatePlan()} /></div> : null}

    </section>
  );
}

function buildControl(mode: ControlMode, decisions: Partial<Record<DecisionField, FieldDecision>>): ExperimentControl {
  const constraint = (field: DecisionField) => ({ source: decisions[field]?.source ?? "default", locked: Boolean(decisions[field]?.locked) });
  return {
    mode,
    optimization_enabled: false,
    metric_constraint: constraint("metric"),
    validation_constraint: constraint("validation"),
    model_constraint: constraint("models"),
    search_constraint: constraint("search_budget")
  };
}
