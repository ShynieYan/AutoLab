import type {
  ConfirmedPlan,
  DatasetSummary,
  ExperimentDraft,
  ExperimentLifecycle,
  ExperimentPlan,
  ExperimentRunStatus,
  ExperimentRunResult,
  ExperimentSummaryResponse,
  ExperimentSourceSummary,
  EvaluationArtifactResponse,
  EvaluationSummary
} from "../types/p0";
import { getRunEvaluationArtifact } from "../api/client";
import { EvaluationArtifactCache } from "./evaluationArtifactCache";
import type { SetupSession } from "../types/setupV2";
import { loadSetupSession, saveSetupSession } from "./setupSessionPersistence";

type WorkflowState = {
  lifecycle: ExperimentLifecycle;
  dataset: DatasetSummary | null;
  draft: ExperimentDraft | null;
  plan: ExperimentPlan | null;
  confirmedPlan: ConfirmedPlan | null;
  runStatus: ExperimentRunStatus | null;
  result: ExperimentRunResult | null;
  summary: ExperimentSummaryResponse | null;
  evaluationSummary: EvaluationSummary | null;
  experimentSource: ExperimentSourceSummary | null;
  evaluationArtifactsByModel: Record<string, EvaluationArtifactResponse>;
  evaluationArtifactLoadingByModel: Record<string, boolean>;
  evaluationArtifactErrorByModel: Record<string, string | null>;
  setupSession: SetupSession | null;
};

const restoredSetupSession = loadSetupSession();
const restoredRunStatus: ExperimentRunStatus | null = restoredSetupSession?.runId && restoredSetupSession.confirmedPlan ? {
  run_id: restoredSetupSession.runId,
  experiment_id: restoredSetupSession.confirmedPlan.experiment_plan.experiment_name,
  status: restoredSetupSession.executionStatus === "completed" ? "completed" : restoredSetupSession.executionStatus === "failed" ? "failed" : "running",
  current_stage: restoredSetupSession.executionStatus,
  current_model: null,
  completed_models: [],
  failed_models: [],
  log_lines: ["已从本地会话恢复实验状态，正在同步后端记录。"],
  plan_id: restoredSetupSession.confirmedPlan.plan_id,
  plan_revision: restoredSetupSession.confirmedPlan.revision,
  control_mode: restoredSetupSession.confirmedPlan.experiment_control.mode,
  confirmed_at: restoredSetupSession.confirmedPlan.confirmed_at
} : null;

const emptyState: WorkflowState = {
  lifecycle: "Draft",
  dataset: null,
  draft: null,
  plan: null,
  confirmedPlan: null,
  runStatus: null,
  result: null,
  summary: null,
  evaluationSummary: null,
  experimentSource: null,
  evaluationArtifactsByModel: {},
  evaluationArtifactLoadingByModel: {},
  evaluationArtifactErrorByModel: {},
  setupSession: null
};

const initialState: WorkflowState = restoredSetupSession ? {
  ...emptyState,
  lifecycle: restoredRunStatus ? lifecycleFromRunStatus(restoredRunStatus) : "Draft",
  dataset: restoredSetupSession.dataset,
  plan: restoredSetupSession.planPreview?.plan ?? restoredSetupSession.confirmedPlan?.experiment_plan ?? null,
  setupSession: restoredSetupSession,
  runStatus: restoredRunStatus
} : emptyState;

let state: WorkflowState = initialState;
const evaluationCache = new EvaluationArtifactCache();

const listeners = new Set<() => void>();

function emit() {
  listeners.forEach((listener) => listener());
}

function lifecycleFromRunStatus(runStatus: ExperimentRunStatus | null): ExperimentLifecycle {
  if (!runStatus) return "Draft";
  return runStatus.status === "completed" || runStatus.status === "failed" ? "Finished" : "Running";
}

function syncEvaluationCache() {
  const snapshot = evaluationCache.snapshot();
  state = {
    ...state,
    evaluationArtifactsByModel: snapshot.artifactsByModel,
    evaluationArtifactLoadingByModel: snapshot.loadingByModel,
    evaluationArtifactErrorByModel: snapshot.errorByModel
  };
}

function clearEvaluationForRun(runId: string | null) {
  evaluationCache.resetForRun(runId);
  syncEvaluationCache();
}

export const workflowStore = {
  getSnapshot: () => state,
  subscribe: (listener: () => void) => {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },
  reset: () => {
    evaluationCache.resetForRun(null);
    saveSetupSession(null);
    if (typeof globalThis.localStorage !== "undefined") globalThis.localStorage.removeItem("autolab.agent.session_id");
    state = emptyState;
    emit();
  },
  setDataset: (dataset: DatasetSummary | null) => {
    evaluationCache.resetForRun(null);
    saveSetupSession(null);
    state = { ...emptyState, dataset };
    emit();
  },
  setDraft: (draft: ExperimentDraft | null) => {
    clearEvaluationForRun(null);
    state = { ...state, lifecycle: "Draft", draft, plan: null, confirmedPlan: null, runStatus: null, result: null, summary: null, evaluationSummary: null, experimentSource: null };
    emit();
  },
  setSetupSession: (setupSession: SetupSession | null) => {
    saveSetupSession(setupSession);
    state = { ...state, setupSession };
    emit();
  },
  updateSetupSession: (update: Partial<SetupSession>) => {
    if (!state.setupSession) return;
    const setupSession = { ...state.setupSession, ...update };
    saveSetupSession(setupSession);
    state = { ...state, setupSession };
    emit();
  },
  setPlan: (plan: ExperimentPlan | null) => {
    clearEvaluationForRun(null);
    state = { ...state, lifecycle: "Draft", plan, confirmedPlan: null, runStatus: null, result: null, summary: null, evaluationSummary: null, experimentSource: null };
    emit();
  },
  setConfirmedPlan: (confirmedPlan: ConfirmedPlan | null) => {
    state = { ...state, confirmedPlan };
    emit();
  },
  setRunStatus: (runStatus: ExperimentRunStatus | null) => {
    const nextRunId = runStatus?.run_id ?? null;
    if (evaluationCache.snapshot().runId !== nextRunId) {
      clearEvaluationForRun(nextRunId);
      state = { ...state, summary: null, evaluationSummary: null, experimentSource: null };
    }
    let setupSession = state.setupSession;
    if (setupSession && runStatus?.plan_id && setupSession.planId === runStatus.plan_id) {
      const executionStatus = runStatus.status === "queued" ? "starting" : runStatus.status;
      const planStatus = runStatus.status === "queued" ? "running" : runStatus.status;
      setupSession = {
        ...setupSession,
        runId: runStatus.run_id ?? setupSession.runId,
        executionStatus,
        planStatus,
        confirmedPlan: setupSession.confirmedPlan ? { ...setupSession.confirmedPlan, status: planStatus } : null
      };
      saveSetupSession(setupSession);
    }
    state = { ...state, lifecycle: lifecycleFromRunStatus(runStatus), runStatus, setupSession };
    emit();
  },
  setResult: (result: ExperimentRunResult | null) => {
    state = { ...state, lifecycle: result ? "Finished" : state.lifecycle, result };
    emit();
  },
  setSummary: (summary: ExperimentSummaryResponse | null) => {
    state = {
      ...state,
      lifecycle: summary ? "Finished" : state.lifecycle,
      summary,
      result: summary?.result ?? state.result,
      evaluationSummary: summary?.evaluation_summary ?? null,
      experimentSource: summary?.experiment_source ?? null
    };
    emit();
  },
  loadEvaluationArtifact: async (runId: string, modelId: string) => {
    const response = await evaluationCache.load(runId, modelId, getRunEvaluationArtifact, () => {
      syncEvaluationCache();
      emit();
    });
    syncEvaluationCache();
    return response;
  }
};
