import type { CurveArtifact } from "../../../types/p0";
import { CurveChart } from "./CurveChart";

export function RocCurveChart({ curve, status, reason }: { curve: CurveArtifact | null; status?: string; reason?: string | null }) {
  const description = curve?.positive_label === "micro-average"
    ? "多分类采用 One-vs-Rest Micro-average；横轴为假阳性率，纵轴为真阳性率。"
    : "横轴为假阳性率，纵轴为真阳性率；虚线为随机分类参考线。";
  return <CurveChart curve={curve} title="ROC 曲线" description={description} xLabel="假阳性率" yLabel="真阳性率" aucLabel="ROC-AUC" unavailableMessage={curveStateMessage("ROC", status, reason)} referenceLine />;
}

function curveStateMessage(name: string, status?: string, reason?: string | null) {
  const detail = reason === "multiclass_roc_pr_not_supported" ? "当前版本暂不生成多分类 ROC / PR 曲线。" : reason;
  if (status === "not_applicable") return `${name} 曲线不适用于当前任务：${detail || "当前多分类策略未实现。"}`;
  if (status === "generation_failed") return `${name} 曲线生成失败：${reason || "未记录失败原因。"}`;
  return `${name} 曲线未生成：${curveReason(reason)}`;
}

function curveReason(reason?: string | null) {
  const known: Record<string, string> = { score_unavailable: "模型未提供可用的概率或决策分数。", positive_label_unavailable: "无法确定二分类正类标签。", single_class_oof: "OOF 真实标签仅包含一个类别。" };
  return reason ? known[reason] ?? reason : "没有保存可用的概率或决策分数。";
}
