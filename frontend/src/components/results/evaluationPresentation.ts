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

export function formatEvaluationMetric(value: number): string {
  return Number.isFinite(value) ? value.toFixed(4) : "-";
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
  DECISION_FUNCTION_FAILED: "模型决策分数提取失败，曲线指标可能不可用。"
};

export function evaluationWarningMessage(code: string): string {
  return warningMessages[code] ?? "存在一项未识别的扩展评估提示，请查看技术日志。";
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
