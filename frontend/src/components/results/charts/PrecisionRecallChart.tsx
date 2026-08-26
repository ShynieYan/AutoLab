import type { CurveArtifact } from "../../../types/p0";
import { CurveChart } from "./CurveChart";

export function PrecisionRecallChart({ curve, status, reason }: { curve: CurveArtifact | null; status?: string; reason?: string | null }) {
  const prefix = curve?.positive_label === "micro-average" ? "多分类采用 One-vs-Rest Micro-average；" : "";
  return <CurveChart curve={curve} title="PR 曲线" description={`${prefix}横轴为召回率，纵轴为精确率。PR-AUC 是当前曲线的梯形面积，不等同于 Average Precision。`} xLabel="召回率" yLabel="精确率" aucLabel="PR-AUC" unavailableMessage={curveStateMessage(status, reason)} />;
}

function curveStateMessage(status?: string, reason?: string | null) {
  const detail = reason === "multiclass_roc_pr_not_supported" ? "当前版本暂不生成多分类 ROC / PR 曲线。" : reason;
  if (status === "not_applicable") return `PR 曲线不适用于当前任务：${detail || "当前多分类策略未实现。"}`;
  if (status === "generation_failed") return `PR 曲线生成失败：${reason || "未记录失败原因。"}`;
  const known: Record<string, string> = { score_unavailable: "模型未提供可用的概率或决策分数。", positive_label_unavailable: "无法确定二分类正类标签。", single_class_oof: "OOF 真实标签仅包含一个类别。" };
  return `PR 曲线未生成：${reason ? known[reason] ?? reason : "没有保存可用的概率或决策分数。"}`;
}
