import type { ConfusionMatrixArtifact, EvaluationWarning } from "../../types/p0";

export type DisplayMetric = { key: string; label: string; value: number };

const metricDefinitions = {
  binary_classification: [
    ["accuracy", "Accuracy"],
    ["precision", "Precision"],
    ["recall", "Recall"],
    ["f1", "F1"],
    ["macro_f1", "Macro F1"],
    ["roc_auc", "ROC-AUC"],
    ["pr_auc", "PR-AUC（曲线面积）"]
  ],
  multiclass_classification: [
    ["accuracy", "Accuracy"],
    ["macro_precision", "Macro Precision"],
    ["macro_recall", "Macro Recall"],
    ["macro_f1", "Macro F1"],
    ["weighted_f1", "Weighted F1"]
  ],
  regression: [
    ["mae", "MAE"],
    ["mse", "MSE"],
    ["rmse", "RMSE"],
    ["r2", "R²"]
  ]
} as const;

export function selectDisplayMetrics(taskType: string | null, metrics: Record<string, number | null>): DisplayMetric[] {
  const task = normalizeTaskType(taskType);
  return metricDefinitions[task].flatMap(([key, label]) => {
    const value = metrics[key];
    return typeof value === "number" && Number.isFinite(value) ? [{ key, label, value }] : [];
  });
}

export function normalizeTaskType(taskType: string | null): keyof typeof metricDefinitions {
  if (taskType === "regression") return "regression";
  if (taskType === "multiclass_classification") return "multiclass_classification";
  return "binary_classification";
}

export function formatTaskType(taskType: string | null): string {
  if (!taskType) return "未知任务";
  const labels: Record<keyof typeof metricDefinitions, string> = {
    binary_classification: "二分类",
    multiclass_classification: "多分类",
    regression: "回归"
  };
  return labels[normalizeTaskType(taskType)];
}

export function formatEvaluationMetric(value: number | null | undefined): string {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(4) : "-";
}

export function topPermutationItems<T>(items: T[], limit = 15): T[] {
  return items.slice(0, Math.max(0, limit));
}

const warningMessages: Record<string, string> = {
  POSITIVE_LABEL_UNAVAILABLE: "未明确正类，ROC 和 PR 指标不可用。",
  SCORE_UNAVAILABLE: "模型未提供概率或决策分数。",
  CLASSIFICATION_SCORE_UNAVAILABLE: "模型未提供可用的概率或决策分数。",
  SINGLE_CLASS_EVALUATION: "验证数据仅包含一个类别，部分指标不可计算。",
  INCOMPLETE_PREDICTION_COVERAGE: "并非所有样本都获得了验证预测。",
  OOF_COVERAGE_INCOMPLETE: "并非所有样本都获得了验证预测。",
  DUPLICATE_PREDICTIONS: "部分样本获得了重复验证预测。",
  OOF_DUPLICATE_PREDICTIONS: "部分样本获得了重复验证预测。",
  MULTICLASS_CURVES_DEFERRED: "多分类曲线评估将在后续版本提供。",
  PREDICT_PROBA_FAILED: "概率输出不可用，系统已尝试使用决策分数。",
  DECISION_FUNCTION_FAILED: "模型决策分数提取失败，ROC / PR 证据可能不可用。",
  CLASSIFICATION_SCORE_EXTRACTION_FAILED: "分类连续分数提取失败，ROC / PR 证据可能不可用。",
  CLASSIFICATION_SCORE_ALIGNMENT_FAILED: "部分 Fold 的分类连续分数无法按样本或类别对齐。",
  DECISION_THRESHOLD_NOT_APPLIED: "配置的分类决策阈值未能应用到验证预测。",
  MIXED_CLASSIFICATION_SCORE_SOURCES: "不同 Fold 使用了不同的连续分数来源，ROC / PR 未生成。",
  LEARNING_CURVE_GENERALIZATION_GAP: "训练分数与验证分数存在明显差距，请结合学习曲线检查泛化表现。",
  LEARNING_CURVE_DATA_SIGNAL: "验证分数随后续训练数据增加而改善，更多数据可能仍有收益。",
  LEARNING_CURVE_UNAVAILABLE: "学习曲线未能完整生成，基础评估结果不受影响。",
  PERMUTATION_IMPORTANCE_UNAVAILABLE: "排列特征重要性未能完整生成，基础评估结果不受影响。",
  EVALUATION_ARTIFACT_READ_FAILED: "模型评估证据读取失败，请查看运行记录。"
};

export function evaluationWarningMessage(code: string, originalMessage?: string): string {
  return warningMessages[code] ?? `${code}：${originalMessage?.trim() || "后端未提供详细说明。"}`;
}

export function deduplicateEvaluationWarnings<T extends { code: string; message?: string; severity?: EvaluationWarning["severity"] }>(warnings: T[]): T[] {
  const priority = { info: 0, warning: 1, critical: 2 } as const;
  const values = new Map<string, T>();
  warnings.forEach((warning) => {
    const current = values.get(warning.code);
    if (!current || priority[warning.severity ?? "warning"] > priority[current.severity ?? "warning"]) values.set(warning.code, warning);
  });
  return [...values.values()];
}

export function warningTone(severity?: EvaluationWarning["severity"]): "info" | "warning" | "critical" {
  return severity ?? "warning";
}

export function isRenderableConfusionMatrix(matrix: ConfusionMatrixArtifact): boolean {
  const size = matrix.labels.length;
  return size > 0 && size <= 20 && matrix.matrix.length === size && matrix.matrix.every((row) => row.length === size);
}

export function confusionMatrixRows(matrix: ConfusionMatrixArtifact): Array<{ actualLabel: string; predictedValues: number[] }> {
  if (!isRenderableConfusionMatrix(matrix)) return [];
  return matrix.labels.map((actualLabel, index) => ({ actualLabel, predictedValues: [...matrix.matrix[index]] }));
}
