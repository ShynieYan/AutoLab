import type { CurveArtifact } from "../../../types/p0";
import { CurveChart } from "./CurveChart";

export function RocCurveChart({ curve }: { curve: CurveArtifact | null }) {
  return <CurveChart curve={curve} title="ROC Curve" description="横轴为False Positive Rate，纵轴为True Positive Rate；虚线为随机分类参考线。" xLabel="False Positive Rate" yLabel="True Positive Rate" aucLabel="ROC-AUC" unavailableMessage="ROC curve is not available for this model." referenceLine />;
}
