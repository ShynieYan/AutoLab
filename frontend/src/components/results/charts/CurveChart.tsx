import { useMemo } from "react";

import type { CurveArtifact } from "../../../types/p0";
import { ChartAxes } from "./ChartAxes";
import { ChartEmptyState } from "./ChartEmptyState";
import { ChartFrame } from "./ChartFrame";
import { buildUnitCurvePath, DEFAULT_PLOT_BOX, formatChartNumber, validCurve } from "./chartMath";

export function CurveChart({
  curve,
  title,
  description,
  xLabel,
  yLabel,
  aucLabel,
  unavailableMessage,
  referenceLine
}: {
  curve: CurveArtifact | null;
  title: string;
  description: string;
  xLabel: string;
  yLabel: string;
  aucLabel: string;
  unavailableMessage: string;
  referenceLine?: boolean;
}) {
  const path = useMemo(() => curve ? buildUnitCurvePath(curve) : "", [curve]);
  const valid = validCurve(curve);
  const metadata = valid && curve ? <>
    <span><strong>{aucLabel}</strong>{curve.auc === null ? "-" : curve.auc.toFixed(4)}</span>
    {curve.positive_label ? <span><strong>{curve.positive_label === "micro-average" ? "平均方式" : "正类"}</strong>{curve.positive_label === "micro-average" ? "Micro-average OVR" : curve.positive_label}</span> : null}
    {curve.source ? <span><strong>分数来源</strong>{curve.source}</span> : null}
  </> : null;
  return (
    <ChartFrame title={title} description={description} metadata={metadata} className="curve-chart" footer={valid && curve ? <p className="chart-keyboard-summary">绘制点数：{curve.x.length} · {aucLabel}：{curve.auc === null ? "-" : formatChartNumber(curve.auc)}</p> : null}>
      {!valid || !curve ? <ChartEmptyState message={unavailableMessage} /> : (
        <div className="svg-chart-wrap">
          <svg className="evaluation-svg-chart" viewBox="0 0 440 310" role="img" tabIndex={0} aria-label={`${title}，${aucLabel} ${curve.auc === null ? "不可用" : curve.auc.toFixed(4)}`}>
            <title>{title}</title>
            <desc>{description}。曲线使用Artifact中的全部{curve.x.length}个点绘制，未在前端重算AUC。</desc>
            <ChartAxes box={DEFAULT_PLOT_BOX} xDomain={{ min: 0, max: 1 }} yDomain={{ min: 0, max: 1 }} xLabel={xLabel} yLabel={yLabel} />
            {referenceLine ? <line className="chart-reference-line" x1={DEFAULT_PLOT_BOX.left} y1={DEFAULT_PLOT_BOX.top + DEFAULT_PLOT_BOX.height} x2={DEFAULT_PLOT_BOX.left + DEFAULT_PLOT_BOX.width} y2={DEFAULT_PLOT_BOX.top} /> : null}
            <path className="chart-curve-path" d={path} />
          </svg>
        </div>
      )}
    </ChartFrame>
  );
}
