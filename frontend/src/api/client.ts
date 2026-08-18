import type {
  DatasetSummary,
  ExperimentDraft,
  ExperimentPlan,
  ExperimentRunResult,
  ExperimentRunStatus,
  CompileFeedback,
  ExperimentSummaryResponse,
  EvaluationArtifactResponse,
  FullDatasetPreview
} from "../types/p0";
import type { ExperimentComparisonResponse, ExperimentDesignSnapshot, ExperimentHistoryDetail, ExperimentHistoryResponse, OptimizationInsight } from "../types/p0";
import type { AgentDryRunResponse, AgentSession, AgentSessionDetail } from "../types/p0";
import type { WorkspaceCleanupPlan, WorkspaceCleanupResult, WorkspaceInventory } from "../types/p0";
import type { AIReview, ConfirmedSetupPlan, ModelCapability, PlanPreviewV2, PlanPreviewV2Request, PlanStateResponse } from "../types/setupV2";

const jsonHeaders = {
  "Content-Type": "application/json"
};

const plannerTimeoutMs = 15000;

async function parseJson<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let message = `Request failed: ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: unknown; message?: unknown; error?: unknown };
      const detail = body.detail ?? body.message ?? body.error;
      if (typeof detail === "string") {
        message = `${message} - ${detail}`;
      } else if (detail && typeof detail === "object" && !Array.isArray(detail) && "message" in detail && typeof (detail as { message?: unknown }).message === "string") {
        const structured = detail as { code?: unknown; message: string };
        const code = typeof structured.code === "string" ? `[${structured.code}] ` : "";
        message = `${message} - ${code}${structured.message}`;
      } else if (Array.isArray(detail) || (detail && typeof detail === "object")) {
        message = `${message} - 请求内容未通过后端校验。`;
      }
    } catch {
      // Keep the status-only error if the response is not JSON.
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export async function previewDataset(file: File): Promise<DatasetSummary> {
  const formData = new FormData();
  formData.append("file", file);
  const summary = await parseJson<DatasetSummary>(
    await fetch("/api/datasets/preview", {
      method: "POST",
      body: formData
    })
  );
  const localPreview = summary.preview.length < summary.rows ? await parseLocalTabularPreview(file) : null;
  return {
    ...summary,
    file_size_bytes: summary.file_size_bytes ?? file.size,
    preview: localPreview && localPreview.length >= summary.preview.length ? localPreview : summary.preview
  };
}

async function parseLocalTabularPreview(file: File): Promise<Record<string, unknown>[] | null> {
  const lowerName = file.name.toLowerCase();
  if (!lowerName.endsWith(".csv") && !lowerName.endsWith(".tsv")) return null;
  const text = await file.text();
  const delimiter = lowerName.endsWith(".tsv") ? "\t" : ",";
  return parseDelimitedText(text, delimiter);
}

function parseDelimitedText(text: string, delimiter: string): Record<string, unknown>[] {
  const rows: string[][] = [];
  let current = "";
  let row: string[] = [];
  let inQuotes = false;

  for (let index = 0; index < text.length; index += 1) {
    const char = text[index];
    const next = text[index + 1];
    if (char === '"' && inQuotes && next === '"') {
      current += '"';
      index += 1;
    } else if (char === '"') {
      inQuotes = !inQuotes;
    } else if (char === delimiter && !inQuotes) {
      row.push(current);
      current = "";
    } else if ((char === "\n" || char === "\r") && !inQuotes) {
      if (char === "\r" && next === "\n") index += 1;
      row.push(current);
      if (row.some((cell) => cell.trim() !== "")) rows.push(row);
      row = [];
      current = "";
    } else {
      current += char;
    }
  }

  row.push(current);
  if (row.some((cell) => cell.trim() !== "")) rows.push(row);
  if (rows.length < 2) return [];

  const headers = rows[0].map((header, index) => header.trim() || `column_${index + 1}`);
  return rows.slice(1).map((values) =>
    Object.fromEntries(headers.map((header, index) => [header, normalizeCell(values[index] ?? "")]))
  );
}

function normalizeCell(value: string): unknown {
  const trimmed = value.trim();
  if (trimmed === "") return null;
  const numeric = Number(trimmed);
  return Number.isFinite(numeric) && /^[-+]?\d+(\.\d+)?$/.test(trimmed) ? numeric : trimmed;
}

export async function getFullDatasetPreview(datasetId: string, sourcePath?: string | null): Promise<FullDatasetPreview> {
  const params = sourcePath ? `?source_path=${encodeURIComponent(sourcePath)}` : "";
  return parseJson<FullDatasetPreview>(await fetch(`/api/datasets/${encodeURIComponent(datasetId)}/full-preview${params}`));
}

export async function createPlanPreview(datasetSummary: DatasetSummary, draft: ExperimentDraft): Promise<ExperimentPlan> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), plannerTimeoutMs);
  try {
    return await parseJson<ExperimentPlan>(
      await fetch("/api/planner/preview", {
        method: "POST",
        headers: jsonHeaders,
        signal: controller.signal,
        body: JSON.stringify({
          dataset_summary: datasetSummary,
          draft
        })
      })
    );
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new Error("Planner request timed out. Please confirm the backend service is available and retry.");
    }
    throw err;
  } finally {
    window.clearTimeout(timeout);
  }
}

export async function reviewDataset(datasetId: string): Promise<AIReview> {
  return parseJson<AIReview>(
    await fetch("/api/setup/review", {
      method: "POST",
      headers: jsonHeaders,
      body: JSON.stringify({ dataset_id: datasetId })
    })
  );
}

export async function getModelCapabilities(taskType?: "classification" | "regression"): Promise<ModelCapability[]> {
  const query = taskType ? `?task_type=${taskType}` : "";
  const response = await parseJson<{ schema_version: string; models: ModelCapability[] }>(
    await fetch(`/api/settings/model-capabilities${query}`)
  );
  return response.models;
}

export async function createPlanPreviewV2(request: PlanPreviewV2Request): Promise<PlanPreviewV2> {
  const controller = new AbortController();
  const timeout = globalThis.setTimeout(() => controller.abort(), plannerTimeoutMs);
  try {
    return await parseJson<PlanPreviewV2>(
      await fetch("/api/planner/preview-v2", {
        method: "POST",
        headers: jsonHeaders,
        signal: controller.signal,
        body: JSON.stringify(request)
      })
    );
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error("实验方案生成超时，请检查后端服务后重试。");
    }
    throw error;
  } finally {
    globalThis.clearTimeout(timeout);
  }
}

export async function confirmSetupPlan(planId: string, revision: number): Promise<ConfirmedSetupPlan> {
  return parseJson<ConfirmedSetupPlan>(
    await fetch(`/api/plans/${encodeURIComponent(planId)}/confirm`, {
      method: "POST",
      headers: jsonHeaders,
      body: JSON.stringify({ revision, confirmed_by: "user" })
    })
  );
}

export async function getSetupPlanState(planId: string): Promise<PlanStateResponse> {
  return parseJson<PlanStateResponse>(
    await fetch(`/api/plans/${encodeURIComponent(planId)}`)
  );
}

type RunApiStatus = "QUEUED" | "RUNNING" | "COMPLETED" | "FAILED";

type RunStartResponse = {
  run_id: string;
  experiment_id: string;
  status: RunApiStatus;
  logs: string[];
  result_summary: {
    status: string;
    best_model: string | null;
    ranking_count: number;
    failed_model_count: number;
  };
  compile_feedback?: CompileFeedback | null;
  plan_id?: string | null;
  plan_revision?: number | null;
  control_mode?: "ai_auto" | "hybrid" | "expert" | null;
  confirmed_at?: string | null;
};

type RunRecordResponse = {
  run_id: string;
  experiment_id: string;
  status: RunApiStatus;
  logs: string[];
  error: string | null;
  compile_feedback?: CompileFeedback | null;
  plan_id?: string | null;
  plan_revision?: number | null;
  control_mode?: "ai_auto" | "hybrid" | "expert" | null;
  confirmed_at?: string | null;
};

export async function startRun(experimentPlan: ExperimentPlan, datasetSummary?: DatasetSummary | null): Promise<ExperimentRunStatus> {
  const response = await parseJson<RunStartResponse>(
    await fetch("/api/run/start", {
      method: "POST",
      headers: jsonHeaders,
      body: JSON.stringify({ experiment_plan: experimentPlan, dataset_summary: datasetSummary ?? undefined })
    })
  );
  return normalizeRunStart(response);
}

export async function startConfirmedPlanRun(confirmedPlanId: string): Promise<ExperimentRunStatus> {
  const response = await parseJson<RunStartResponse>(
    await fetch("/api/run/start", {
      method: "POST",
      headers: jsonHeaders,
      body: JSON.stringify({ confirmed_plan_id: confirmedPlanId })
    })
  );
  return normalizeRunStart(response);
}

export async function getRunStatus(runId: string): Promise<ExperimentRunStatus> {
  const response = await parseJson<RunRecordResponse>(await fetch(`/api/run/${runId}`));
  return normalizeRunRecord(response);
}

export async function getRunResult(runId: string): Promise<ExperimentRunResult> {
  return parseJson<ExperimentRunResult>(await fetch(`/api/run/${runId}/result`));
}

export async function getRunSummary(runId: string): Promise<ExperimentSummaryResponse> {
  return parseJson<ExperimentSummaryResponse>(await fetch(`/api/run/${runId}/summary`));
}

export async function getRunEvaluationArtifact(runId: string, modelId: string): Promise<EvaluationArtifactResponse> {
  try {
    return await parseJson<EvaluationArtifactResponse>(
      await fetch(`/api/run/${encodeURIComponent(runId)}/evaluation/${encodeURIComponent(modelId)}`)
    );
  } catch (error) {
    if (error instanceof Error && error.message.includes("409")) {
      throw new Error("实验结果尚未生成。请等待运行完成后重试。");
    }
    throw error;
  }
}

export async function getExperimentHistory(params: { query?: string; status?: string; task_type?: string; sort?: string; page?: number; page_size?: number } = {}): Promise<ExperimentHistoryResponse> {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => { if (value !== undefined && value !== "") query.set(key, String(value)); });
  const suffix = query.size ? `?${query.toString()}` : "";
  return parseJson<ExperimentHistoryResponse>(await fetch(`/api/experiments${suffix}`));
}
export async function getExperimentNavigationSummary(): Promise<import("../types/p0").ExperimentNavigationSummary> {
  return parseJson(await fetch("/api/experiments/navigation-summary"));
}

export async function getExperimentHistoryDetail(runId: string): Promise<ExperimentHistoryDetail> {
  return parseJson<ExperimentHistoryDetail>(await fetch(`/api/experiments/${encodeURIComponent(runId)}`));
}

export async function getExperimentDesignSnapshot(runId: string): Promise<ExperimentDesignSnapshot> {
  return parseJson<ExperimentDesignSnapshot>(await fetch(`/api/experiments/${encodeURIComponent(runId)}/design-snapshot`));
}

export async function compareExperiments(runA: string, runB: string): Promise<ExperimentComparisonResponse> {
  const query = new URLSearchParams({ run_a: runA, run_b: runB });
  return parseJson<ExperimentComparisonResponse>(await fetch(`/api/experiments/compare?${query.toString()}`));
}

export async function getReproducibilityManifest(runId: string): Promise<import("../types/p0").ReproducibilityManifest> {
  return parseJson(await fetch(`/api/experiments/${encodeURIComponent(runId)}/reproducibility-manifest`));
}

export async function createDraftFromHistory(runId: string): Promise<{ source_run_id: string; source_plan_id: string; dataset: import("../types/p0").DatasetSummary; review: import("../types/setupV2").AIReview; preview: import("../types/setupV2").PlanPreviewV2 }> {
  return parseJson(await fetch(`/api/experiments/${encodeURIComponent(runId)}/create-draft`, { method: "POST" }));
}
export async function getReproductionPreflight(runId: string): Promise<import("../types/p0").ReproductionPreflight> {
  return parseJson(await fetch(`/api/experiments/${encodeURIComponent(runId)}/reproduction-preflight`, { method: "POST" }));
}
export async function getRunLineage(runId: string): Promise<import("../types/p0").LineageGraph> {
  return parseJson(await fetch(`/api/experiments/${encodeURIComponent(runId)}/lineage`));
}

export async function getOptimizationInsights(runId: string): Promise<OptimizationInsight[]> {
  return parseJson<OptimizationInsight[]>(await fetch(`/api/experiments/${encodeURIComponent(runId)}/optimization-insights`));
}

export async function createAgentSession(payload: Record<string, unknown>): Promise<AgentSession> {
  const budget = payload.budget as { max_rounds?: number; max_total_trials?: number; max_runtime_minutes?: number } | undefined;
  if (!budget || !Number.isInteger(budget.max_rounds) || Number(budget.max_rounds) < 1 || Number(budget.max_rounds) > 3) throw new Error("最大优化轮次必须为 1–3 的整数，请修改后再授权。");
  if (!Number.isInteger(budget.max_total_trials) || Number(budget.max_total_trials) < 1 || Number(budget.max_total_trials) > 100) throw new Error("最大试验次数必须为 1–100 的整数，请修改后再授权。");
  if (!Number.isFinite(budget.max_runtime_minutes) || Number(budget.max_runtime_minutes) < 1) throw new Error("最大运行时间必须大于或等于 1 分钟，请修改后再授权。");
  return parseJson<AgentSession>(await fetch("/api/agent/sessions", { method: "POST", headers: jsonHeaders, body: JSON.stringify(payload) }));
}
export async function authorizeAgentSession(sessionId: string): Promise<AgentSession> {
  return parseJson<AgentSession>(await fetch(`/api/agent/sessions/${encodeURIComponent(sessionId)}/authorize`, { method: "POST" }));
}
export async function dryRunAgentSession(sessionId: string): Promise<AgentDryRunResponse> {
  return parseJson<AgentDryRunResponse>(await fetch(`/api/agent/sessions/${encodeURIComponent(sessionId)}/dry-run`, { method: "POST" }));
}
export async function runAgentSession(sessionId: string): Promise<AgentSessionDetail> {
  return parseJson<AgentSessionDetail>(await fetch(`/api/agent/sessions/${encodeURIComponent(sessionId)}/run`, { method: "POST" }));
}
export async function runAgentRound(sessionId: string): Promise<AgentSessionDetail> {
  return parseJson<AgentSessionDetail>(await fetch(`/api/agent/sessions/${encodeURIComponent(sessionId)}/run-round`, { method: "POST" }));
}
export async function getAgentSession(sessionId: string): Promise<AgentSessionDetail> {
  return parseJson<AgentSessionDetail>(await fetch(`/api/agent/sessions/${encodeURIComponent(sessionId)}`));
}
export async function getAgentSessions(confirmedPlanId: string): Promise<AgentSession[]> {
  const query = new URLSearchParams({ confirmed_plan_id: confirmedPlanId });
  return parseJson<AgentSession[]>(await fetch(`/api/agent/sessions?${query.toString()}`));
}
export async function pauseAgentSession(sessionId: string): Promise<AgentSession> { return parseJson<AgentSession>(await fetch(`/api/agent/sessions/${encodeURIComponent(sessionId)}/pause`, { method: "POST" })); }
export async function resumeAgentSession(sessionId: string): Promise<AgentSession> { return parseJson<AgentSession>(await fetch(`/api/agent/sessions/${encodeURIComponent(sessionId)}/resume`, { method: "POST" })); }
export async function cancelAgentSession(sessionId: string): Promise<AgentSession> { return parseJson<AgentSession>(await fetch(`/api/agent/sessions/${encodeURIComponent(sessionId)}/cancel`, { method: "POST" })); }

function normalizeRunStart(response: RunStartResponse): ExperimentRunStatus {
  const status = normalizeRunStatus(response.status);
  return {
    run_id: response.run_id,
    experiment_id: response.experiment_id,
    status,
    current_stage: status === "completed" ? "completed" : status,
    current_model: response.result_summary.best_model,
    completed_models: [],
    failed_models: [],
    log_lines: response.logs,
    compile_feedback: response.compile_feedback ?? null,
    plan_id: response.plan_id ?? null,
    plan_revision: response.plan_revision ?? null,
    control_mode: response.control_mode ?? null,
    confirmed_at: response.confirmed_at ?? null
  };
}

function normalizeRunRecord(response: RunRecordResponse): ExperimentRunStatus {
  const status = normalizeRunStatus(response.status);
  return {
    run_id: response.run_id,
    experiment_id: response.experiment_id,
    status,
    current_stage: status === "completed" ? "completed" : status,
    current_model: null,
    completed_models: [],
    failed_models: [],
    log_lines: response.logs,
    compile_feedback: response.compile_feedback ?? null,
    plan_id: response.plan_id ?? null,
    plan_revision: response.plan_revision ?? null,
    control_mode: response.control_mode ?? null,
    confirmed_at: response.confirmed_at ?? null
  };
}

function normalizeRunStatus(status: RunApiStatus): ExperimentRunStatus["status"] {
  return status.toLowerCase() as ExperimentRunStatus["status"];
}

export async function getWorkspaceInventory(): Promise<WorkspaceInventory> {
  return parseJson<WorkspaceInventory>(await fetch("/api/workspace/inventory"));
}
export async function previewWorkspaceCleanup(olderThanDays = 30): Promise<WorkspaceCleanupPlan> {
  return parseJson<WorkspaceCleanupPlan>(await fetch("/api/workspace/cleanup/preview", { method: "POST", headers: jsonHeaders, body: JSON.stringify({ categories: ["temporary", "uploads", "exports"], older_than_days: olderThanDays }) }));
}
export async function executeWorkspaceCleanup(cleanupId: string): Promise<WorkspaceCleanupResult> {
  return parseJson<WorkspaceCleanupResult>(await fetch("/api/workspace/cleanup/execute", { method: "POST", headers: jsonHeaders, body: JSON.stringify({ cleanup_id: cleanupId }) }));
}
export async function createModelExport(runId: string, modelId: string): Promise<import("../types/p0").ModelExportRecord> {
  return parseJson(await fetch(`/api/runs/${encodeURIComponent(runId)}/models/${encodeURIComponent(modelId)}/exports`, { method: "POST" }));
}
export async function getRunModelExports(runId: string): Promise<import("../types/p0").ModelExportRecord[]> {
  return parseJson(await fetch(`/api/runs/${encodeURIComponent(runId)}/exports`));
}
export async function getModelPackageManifest(exportId: string): Promise<import("../types/p0").ModelPackageManifest> {
  return parseJson(await fetch(`/api/exports/${encodeURIComponent(exportId)}/manifest`));
}
export async function downloadModelPackage(runId: string, exportId: string, fileName: string): Promise<void> {
  const response = await fetch(`/api/runs/${encodeURIComponent(runId)}/delivery/model-packages/${encodeURIComponent(exportId)}/download`);
  if (!response.ok) {
    let message = `模型交付包下载失败（HTTP ${response.status}）`;
    try { const value = await response.json() as { detail?: string }; if (value.detail) message = value.detail; } catch { /* keep fallback */ }
    throw new Error(message);
  }
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = url; anchor.download = fileName || `autolab-model-package-${runId}.zip`;
  document.body.appendChild(anchor); anchor.click(); anchor.remove(); URL.revokeObjectURL(url);
}
export async function getDeploymentValidation(exportId: string): Promise<import("../types/p0").DeploymentValidationArtifact> {
  return parseJson(await fetch(`/api/exports/${encodeURIComponent(exportId)}/deployment-validation`));
}
export async function getExperimentIntelligence(runId: string): Promise<import("../types/p0").ExperimentIntelligenceReport> {
  return parseJson(await fetch(`/api/runs/${encodeURIComponent(runId)}/intelligence`));
}
export async function createDeploymentValidation(exportId: string): Promise<import("../types/p0").DeploymentValidationArtifact> {
  return parseJson(await fetch(`/api/exports/${encodeURIComponent(exportId)}/deployment-validation`, { method: "POST" }));
}
export async function generateExperimentIntelligence(runId: string, baselineRunId?: string): Promise<import("../types/p0").ExperimentIntelligenceReport> {
  const query = baselineRunId ? `?baseline_run_id=${encodeURIComponent(baselineRunId)}` : "";
  return parseJson(await fetch(`/api/runs/${encodeURIComponent(runId)}/intelligence${query}`, { method: "POST" }));
}
export async function getLLMSettings(): Promise<import("../types/p0").LLMSettings> { return parseJson(await fetch("/api/settings/llm")); }
export async function saveLLMSettings(value: { provider_type: string; base_url: string; model: string; api_key?: string; timeout_seconds: number; enabled: boolean; privacy_mode: boolean; agent_optimization_mode: "rule_based" | "llm_guided" }): Promise<import("../types/p0").LLMSettings> { return parseJson(await fetch("/api/settings/llm", { method: "POST", headers: jsonHeaders, body: JSON.stringify(value) })); }
export async function testLLMConnection(): Promise<import("../types/p0").LLMSettings> { return parseJson(await fetch("/api/settings/llm/test-connection", { method: "POST" })); }
export async function createAlgorithmReport(runId: string, format: "html" | "markdown" | "json", includeLlmDraft = false): Promise<import("../types/p0").AlgorithmReportManifest> { return parseJson(await fetch(`/api/runs/${encodeURIComponent(runId)}/reports`, { method: "POST", headers: jsonHeaders, body: JSON.stringify({ format, include_llm_draft: includeLlmDraft, language: "zh-CN" }) })); }
export async function getRunAlgorithmReports(runId: string): Promise<import("../types/p0").AlgorithmReportManifest[]> { return parseJson(await fetch(`/api/runs/${encodeURIComponent(runId)}/reports`)); }
export async function createDeploymentCodePreview(exportId: string, target: "python" | "c-interface" | "both"): Promise<import("../types/p0").DeploymentCodePreview> { return parseJson(await fetch(`/api/exports/${encodeURIComponent(exportId)}/code-preview`, { method: "POST", headers: jsonHeaders, body: JSON.stringify({ target, include_notes: true }) })); }
export async function getDeploymentCodePreviews(exportId: string): Promise<import("../types/p0").DeploymentCodePreview[]> { return parseJson(await fetch(`/api/exports/${encodeURIComponent(exportId)}/code-previews`)); }
export async function getExperimentSuggestions(runId: string): Promise<import("../types/p0").ExperimentSuggestion[]> { return parseJson(await fetch(`/api/experiments/${encodeURIComponent(runId)}/suggestions`)); }
export async function generateExperimentSuggestion(runId: string, mode: "rule" | "llm", experimentGoal: string): Promise<import("../types/p0").ExperimentSuggestion> { return parseJson(await fetch(`/api/experiments/${encodeURIComponent(runId)}/suggestions`, { method: "POST", headers: jsonHeaders, body: JSON.stringify({ mode, experiment_goal: experimentGoal || null }) })); }
export async function abandonExperimentSuggestion(suggestionId: string): Promise<import("../types/p0").ExperimentSuggestion> { return parseJson(await fetch(`/api/experiments/suggestions/${encodeURIComponent(suggestionId)}/abandon`, { method: "POST" })); }
export async function createAdvisorCandidateDraft(suggestionId: string, selectedChangeIds: string[]): Promise<import("../types/p0").AdvisorCandidateDraft> { return parseJson(await fetch(`/api/experiments/suggestions/${encodeURIComponent(suggestionId)}/candidate-draft`, { method: "POST", headers: jsonHeaders, body: JSON.stringify({ selected_change_ids: selectedChangeIds, overrides: {}, confirmed_by_user: true }) })); }
