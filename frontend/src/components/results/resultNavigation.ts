export const resultTabs = ["实验结论", "模型评估", "实验交付", "复现与审计"] as const;
export type ResultTab = (typeof resultTabs)[number];

export function availableResultTabs(hasResult: boolean, runFailed: boolean): readonly ResultTab[] {
  if (hasResult) return resultTabs;
  if (runFailed) return ["模型评估", "复现与审计"];
  return [];
}

export function initialResultTab(hasResult: boolean, runFailed: boolean): ResultTab {
  return !hasResult && runFailed ? "复现与审计" : "实验结论";
}
