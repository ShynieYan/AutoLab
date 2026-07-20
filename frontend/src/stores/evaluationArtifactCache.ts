import type { EvaluationArtifactResponse } from "../types/p0";

export type EvaluationArtifactCacheSnapshot = {
  runId: string | null;
  artifactsByModel: Record<string, EvaluationArtifactResponse>;
  loadingByModel: Record<string, boolean>;
  errorByModel: Record<string, string | null>;
};

export class EvaluationArtifactCache {
  private snapshotValue: EvaluationArtifactCacheSnapshot = emptySnapshot(null);
  private requests = new Map<string, Promise<EvaluationArtifactResponse | null>>();

  snapshot(): EvaluationArtifactCacheSnapshot {
    return {
      runId: this.snapshotValue.runId,
      artifactsByModel: { ...this.snapshotValue.artifactsByModel },
      loadingByModel: { ...this.snapshotValue.loadingByModel },
      errorByModel: { ...this.snapshotValue.errorByModel }
    };
  }

  resetForRun(runId: string | null): boolean {
    if (this.snapshotValue.runId === runId) return false;
    this.requests.clear();
    this.snapshotValue = emptySnapshot(runId);
    return true;
  }

  async load(
    runId: string,
    modelId: string,
    loader: (runId: string, modelId: string) => Promise<EvaluationArtifactResponse>,
    onChange: () => void
  ): Promise<EvaluationArtifactResponse | null> {
    this.resetForRun(runId);
    const cached = this.snapshotValue.artifactsByModel[modelId];
    if (cached) return cached;
    const requestKey = `${runId}:${modelId}`;
    const existing = this.requests.get(requestKey);
    if (existing) return existing;

    this.snapshotValue = {
      ...this.snapshotValue,
      loadingByModel: { ...this.snapshotValue.loadingByModel, [modelId]: true },
      errorByModel: { ...this.snapshotValue.errorByModel, [modelId]: null }
    };
    onChange();
    const request = loader(runId, modelId)
      .then((response) => {
        if (this.snapshotValue.runId !== runId) return response;
        this.snapshotValue = {
          ...this.snapshotValue,
          artifactsByModel: { ...this.snapshotValue.artifactsByModel, [modelId]: response },
          loadingByModel: { ...this.snapshotValue.loadingByModel, [modelId]: false }
        };
        return response;
      })
      .catch((error: unknown) => {
        if (this.snapshotValue.runId !== runId) return null;
        this.snapshotValue = {
          ...this.snapshotValue,
          loadingByModel: { ...this.snapshotValue.loadingByModel, [modelId]: false },
          errorByModel: {
            ...this.snapshotValue.errorByModel,
            [modelId]: error instanceof Error ? error.message : "无法加载该模型的详细评估结果。"
          }
        };
        return null;
      })
      .finally(() => {
        if (this.requests.get(requestKey) === request) this.requests.delete(requestKey);
        if (this.snapshotValue.runId === runId) onChange();
      });
    this.requests.set(requestKey, request);
    return request;
  }
}

function emptySnapshot(runId: string | null): EvaluationArtifactCacheSnapshot {
  return {
    runId,
    artifactsByModel: {},
    loadingByModel: {},
    errorByModel: {}
  };
}
