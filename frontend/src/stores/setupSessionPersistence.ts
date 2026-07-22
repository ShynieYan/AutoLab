import type { AgentOptimizationDraft, SetupSession } from "../types/setupV2";

const STORAGE_KEY = "autolab.setup-v2.session";

export function serializeSetupSession(session: SetupSession): string {
  return JSON.stringify({
    ...session,
    dataset: { ...session.dataset, preview: [] }
  });
}

export function deserializeSetupSession(value: string): SetupSession | null {
  try {
    const parsed = JSON.parse(value) as SetupSession;
    if (!parsed?.dataset?.dataset_id || !parsed.currentStage) return null;
    const migrated = migrateDeploymentConstraints(parsed);
    return {
      ...migrated,
      runId: parsed.runId ?? null,
      executionStatus: parsed.executionStatus ?? "idle",
      executionMode: parsed.executionMode ?? "agent_optimization",
      agentOptimizationDraft: {
        template: "performance",
        strength: "standard",
        targetValue: null,
        maxRounds: 3,
        maxTotalTrials: 100,
        maxRuntimeMinutes: 120,
        considerModelSize: false,
        considerStability: true,
        mutableFields: ["models", "search_space", "trial_allocation", "model_complexity"],
        authorizationConfirmed: false,
        ...(parsed.agentOptimizationDraft as Partial<AgentOptimizationDraft> | undefined)
      }
    };
  } catch {
    return null;
  }
}

function migrateDeploymentConstraints(session: SetupSession): SetupSession {
  const migratePlan = <T extends { resource_constraints?: Record<string, unknown> }>(plan: T | null | undefined): T | null | undefined => {
    if (!plan?.resource_constraints || "flash_limit_enabled" in plan.resource_constraints) return plan;
    const legacy = plan.resource_constraints;
    return {
      ...plan,
      resource_constraints: {
        flash_limit_enabled: Boolean(legacy.model_size_limit_enabled),
        flash_limit_kb: legacy.model_size_limit_kb ?? null,
        ram_limit_enabled: false,
        ram_limit_kb: null
      }
    };
  };
  const planPreview = session.planPreview ? { ...session.planPreview, plan: migratePlan(session.planPreview.plan) ?? session.planPreview.plan } : null;
  const confirmedPlan = session.confirmedPlan ? { ...session.confirmedPlan, experiment_plan: migratePlan(session.confirmedPlan.experiment_plan) ?? session.confirmedPlan.experiment_plan } : null;
  return { ...session, planPreview, confirmedPlan };
}

export function loadSetupSession(): SetupSession | null {
  if (typeof globalThis.localStorage === "undefined") return null;
  try {
    const value = globalThis.localStorage.getItem(STORAGE_KEY);
    if (!value) return null;
    const session = deserializeSetupSession(value);
    if (!session) globalThis.localStorage.removeItem(STORAGE_KEY);
    return session;
  } catch {
    return null;
  }
}

export function saveSetupSession(session: SetupSession | null): void {
  if (typeof globalThis.localStorage === "undefined") return;
  try {
    if (session) globalThis.localStorage.setItem(STORAGE_KEY, serializeSetupSession(session));
    else globalThis.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Storage may be disabled or full. The in-memory session remains usable.
  }
}
