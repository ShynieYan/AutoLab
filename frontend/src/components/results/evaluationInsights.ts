import type { AnalysisReport, EvaluationArtifactResponse } from "../../types/p0";

export type EvaluationRuleInsight = {
  code: string;
  message: string;
  tone: "info" | "warning" | "critical";
  source: "Evaluation Rule";
};

export type AnalystInterpretation = {
  available: boolean;
  recommendation: AnalysisReport["recommendation"] | null;
  recommendedModel: string | null;
  summary: string | null;
  reasons: AnalysisReport["reasons"];
  warnings: AnalysisReport["warnings"];
};

export function buildAnalystInterpretation(analysis: AnalysisReport | null): AnalystInterpretation {
  if (!analysis) {
    return { available: false, recommendation: null, recommendedModel: null, summary: null, reasons: [], warnings: [] };
  }
  return {
    available: true,
    recommendation: analysis.recommendation,
    recommendedModel: analysis.best_model,
    summary: analysis.summary,
    reasons: [...analysis.reasons],
    warnings: [...analysis.warnings]
  };
}

export function buildEvaluationRuleInsights(response: EvaluationArtifactResponse | null): EvaluationRuleInsight[] {
  if (!response?.available || !response.artifact) return [];
  const artifact = response.artifact;
  const insights: EvaluationRuleInsight[] = [];
  if (artifact.classification) {
    const accuracy = finiteMetric(artifact.scalar_metrics.accuracy);
    const macroRecall = finiteMetric(artifact.scalar_metrics.macro_recall);
    if (accuracy !== null && macroRecall !== null && accuracy >= 0.8 && accuracy - macroRecall >= 0.1) {
      insights.push({
        code: "ACCURACY_MACRO_RECALL_GAP",
        message: "模型整体准确率较高，但宏平均召回率明显偏低，部分类别识别能力可能较弱。",
        tone: "warning",
        source: "Evaluation Rule"
      });
    }
    const bySupport = [...artifact.classification.class_metrics].sort((left, right) => left.support - right.support);
    const minority = bySupport[0];
    const hasDistinctMinority = Boolean(minority && (bySupport.length === 1 || minority.support < bySupport[1].support));
    if (hasDistinctMinority && minority.recall !== null && Number.isFinite(minority.recall) && minority.recall < 0.7) {
      insights.push({
        code: "MINORITY_RECALL_LOW",
        message: `少数类别“${minority.label}”的召回率较低，需要关注漏检风险并复核决策阈值。`,
        tone: "critical",
        source: "Evaluation Rule"
      });
    }
    const rocAuc = finiteMetric(artifact.scalar_metrics.roc_auc);
    const prAuc = finiteMetric(artifact.scalar_metrics.pr_auc);
    if (rocAuc !== null && prAuc !== null && rocAuc >= 0.8 && rocAuc - prAuc >= 0.15) {
      insights.push({
        code: "ROC_PR_GAP",
        message: "ROC-AUC较高但PR-AUC明显偏低，模型排序能力较强，但正类预测效果可能受到类别比例影响。",
        tone: "warning",
        source: "Evaluation Rule"
      });
    }
  }
  if (artifact.regression) {
    const r2 = finiteMetric(artifact.scalar_metrics.r2);
    if (r2 !== null && r2 < 0) {
      insights.push({
        code: "NEGATIVE_R2",
        message: "R²为负，当前模型预测效果弱于使用目标均值作为预测的简单基线。",
        tone: "critical",
        source: "Evaluation Rule"
      });
    }
    const mae = finiteMetric(artifact.scalar_metrics.mae);
    const rmse = finiteMetric(artifact.scalar_metrics.rmse);
    if (mae !== null && rmse !== null && mae > 0 && rmse >= mae * 1.5) {
      insights.push({
        code: "RMSE_MAE_GAP",
        message: "RMSE明显高于MAE，可能存在少量误差较大的预测样本，建议优先复核异常残差。",
        tone: "warning",
        source: "Evaluation Rule"
      });
    }
  }
  return insights;
}

function finiteMetric(value: number | null | undefined): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}
