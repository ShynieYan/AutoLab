import type { CurveArtifact } from "../../../types/p0";
import { CurveChart } from "./CurveChart";

export function PrecisionRecallChart({ curve }: { curve: CurveArtifact | null }) {
  return <CurveChart curve={curve} title="Precision-Recall Curve" description="横轴使用Artifact.x（Recall），纵轴使用Artifact.y（Precision）。PR-AUC是所显示曲线的梯形面积，不是Average Precision。" xLabel="Recall" yLabel="Precision" aucLabel="PR-AUC" unavailableMessage="Precision-Recall curve is not available for this model." />;
}
