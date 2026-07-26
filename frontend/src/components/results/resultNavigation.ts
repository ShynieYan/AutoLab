export const resultTabs = ["实验结论", "模型评估", "实验交付", "运行记录与审计"] as const;
export type ResultTab = (typeof resultTabs)[number];

export const resultTabKeys = ["conclusion", "evaluation", "delivery", "audit"] as const;
export type ResultTabKey = (typeof resultTabKeys)[number];

const tabToKey: Record<ResultTab, ResultTabKey> = {
  实验结论: "conclusion",
  模型评估: "evaluation",
  实验交付: "delivery",
  运行记录与审计: "audit"
};

const keyToTab: Record<ResultTabKey, ResultTab> = {
  conclusion: "实验结论",
  evaluation: "模型评估",
  delivery: "实验交付",
  audit: "运行记录与审计"
};

export type ResultLocation = { runId: string; tab: ResultTab };

export function resultTabKey(tab: ResultTab): ResultTabKey {
  return tabToKey[tab];
}

export function resultTabFromKey(value: string | null | undefined): ResultTab {
  return value && resultTabKeys.includes(value as ResultTabKey)
    ? keyToTab[value as ResultTabKey]
    : "实验结论";
}

export function resultUrl(runId: string, tab: ResultTab = "实验结论"): string {
  return `#/results/${encodeURIComponent(runId)}?tab=${resultTabKey(tab)}`;
}

export function parseResultHash(hash: string): ResultLocation | null {
  const match = hash.match(/^#\/results\/([^?/#]+)(?:\?(.+))?$/);
  if (!match) return null;
  const params = new URLSearchParams(match[2] ?? "");
  try {
    return { runId: decodeURIComponent(match[1]), tab: resultTabFromKey(params.get("tab")) };
  } catch {
    return null;
  }
}

export function availableResultTabs(hasResult: boolean, runFailed: boolean): readonly ResultTab[] {
  if (hasResult) return resultTabs;
  if (runFailed) return ["模型评估", "运行记录与审计"];
  return [];
}

export function initialResultTab(hasResult: boolean, runFailed: boolean): ResultTab {
  return !hasResult && runFailed ? "运行记录与审计" : "实验结论";
}
