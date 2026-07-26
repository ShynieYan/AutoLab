import type { DatasetSummary } from "../types/p0";
import type { AIReview, FieldDecision, SetupSession } from "../types/setupV2";

export function createSetupSession(dataset: DatasetSummary, review: AIReview | null): SetupSession {
  return {
    dataset,
    aiReview: review,
    semanticConfirmation: { target: null, group: null },
    controlMode: "hybrid",
    fieldDecisions: {},
    planPreview: null,
    planId: null,
    planRevision: 0,
    planStatus: null,
    capabilityCheck: null,
    confirmedPlan: null,
    confirmedPlanId: null,
    runId: null,
    executionStatus: "idle",
    confirmationStatus: "draft",
    currentStage: "analysis",
    executionMode: "agent_optimization",
    agentOptimizationDraft: {
      template: "performance",
      strength: "standard",
      targetValue: null,
      maxRounds: 3,
      maxTotalTrials: 100,
      maxRuntimeMinutes: 120,
      considerModelSize: false,
      considerStability: true,
      mutableFields: ["models", "search_space", "trial_allocation", "model_complexity", "class_imbalance"],
      authorizationConfirmed: false
    }
  };
}

export function userDecision(value: unknown, reason: string, locked = true): FieldDecision {
  return { value, source: "user", locked, reason };
}

export function invalidatePlan(session: SetupSession): SetupSession {
  if (
    session.runId
    || session.executionStatus !== "idle"
    || ["running", "completed", "failed"].includes(session.planStatus ?? "")
  ) {
    return session;
  }
  return {
    ...session,
    planPreview: null,
    planStatus: session.planId ? "stale" : null,
    capabilityCheck: null,
    confirmedPlan: null,
    confirmedPlanId: null,
    runId: null,
    executionStatus: "idle",
    confirmationStatus: "draft"
  };
}
