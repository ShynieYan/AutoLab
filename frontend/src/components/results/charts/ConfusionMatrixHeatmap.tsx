import { useState } from "react";

import type { ConfusionMatrixArtifact } from "../../../types/p0";
import { ChartEmptyState } from "./ChartEmptyState";
import { ChartFrame } from "./ChartFrame";
import { ChartTooltip } from "./ChartTooltip";
import { confusionHeatmapMode, matrixDimensionsValid } from "./chartMath";

export function ConfusionMatrixHeatmap({ artifact }: { artifact: ConfusionMatrixArtifact }) {
  const mode = confusionHeatmapMode(artifact.labels.length);
  const valid = matrixDimensionsValid(artifact.labels, artifact.matrix, artifact.normalized_matrix);
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);
  if (!valid) return <ChartFrame title="Confusion Matrix Heatmap" description="Rows = Actual，Columns = Predicted。" wide><ChartEmptyState message="混淆矩阵维度异常，热力图不可用。" /></ChartFrame>;
  if (mode === "hidden") return <ChartFrame title="Confusion Matrix Heatmap" description="Rows = Actual，Columns = Predicted。" wide><ChartEmptyState message="类别数量达到20或更多，热力图已隐藏，请查看数字表和详细类别指标。" /></ChartFrame>;

  const size = artifact.labels.length;
  const cellSize = mode === "compact" ? 44 : 62;
  const labelArea = mode === "compact" ? 116 : 126;
  const topArea = mode === "compact" ? 112 : 104;
  const width = labelArea + size * cellSize + 24;
  const height = topArea + size * cellSize + 38;
  const maxCount = Math.max(1, ...artifact.matrix.flat());
  const selectedRow = selectedIndex === null ? null : Math.floor(selectedIndex / size);
  const selectedColumn = selectedIndex === null ? null : selectedIndex % size;
  const selectedCount = selectedRow === null || selectedColumn === null ? null : artifact.matrix[selectedRow][selectedColumn];
  const selectedRatio = selectedRow === null || selectedColumn === null || artifact.normalized_matrix === null ? null : artifact.normalized_matrix[selectedRow][selectedColumn];
  const moveSelection = (key: string) => {
    const current = selectedIndex ?? 0;
    const row = Math.floor(current / size);
    const column = current % size;
    if (key === "ArrowRight") setSelectedIndex(row * size + Math.min(size - 1, column + 1));
    if (key === "ArrowLeft") setSelectedIndex(row * size + Math.max(0, column - 1));
    if (key === "ArrowDown") setSelectedIndex(Math.min(size - 1, row + 1) * size + column);
    if (key === "ArrowUp") setSelectedIndex(Math.max(0, row - 1) * size + column);
  };
  return (
    <ChartFrame title="Confusion Matrix Heatmap" description="Rows = Actual，Columns = Predicted。格内为后端返回的样本数与可选归一化比例。" wide metadata={<span><strong>Classes</strong>{size}</span>}>
      <div className={`heatmap-scroll ${mode}`}>
        <div className="svg-chart-wrap heatmap-wrap" style={{ minWidth: `${Math.min(width, 960)}px` }}>
          <svg className="evaluation-svg-chart heatmap-chart" viewBox={`0 0 ${width} ${height}`} role="grid" tabIndex={0} aria-label={`${size}类混淆矩阵热力图，行是真实类别，列是预测类别`} onKeyDown={(event) => { if (event.key.startsWith("Arrow")) { event.preventDefault(); moveSelection(event.key); } }} onFocus={() => setSelectedIndex((value) => value ?? 0)}>
            <title>Confusion Matrix Heatmap</title><desc>行表示Actual，列表示Predicted。使用方向键逐格检查。</desc>
            <text className="heatmap-axis-title" x={labelArea + size * cellSize / 2} y={18} textAnchor="middle">Predicted</text>
            <text className="heatmap-axis-title" transform={`translate(16 ${topArea + size * cellSize / 2}) rotate(-90)`} textAnchor="middle">Actual</text>
            {artifact.labels.map((label, column) => <text key={`column-${label}`} className="heatmap-label" transform={`translate(${labelArea + column * cellSize + cellSize / 2} ${topArea - 10}) rotate(-38)`} textAnchor="start"><title>{label}</title>{shortLabel(label, mode)}</text>)}
            {artifact.labels.map((label, row) => <text key={`row-${label}`} className="heatmap-label" x={labelArea - 9} y={topArea + row * cellSize + cellSize / 2 + 4} textAnchor="end"><title>{label}</title>{shortLabel(label, mode)}</text>)}
            {artifact.matrix.flatMap((row, rowIndex) => row.map((count, columnIndex) => {
              const index = rowIndex * size + columnIndex;
              const ratio = artifact.normalized_matrix?.[rowIndex][columnIndex] ?? null;
              const x = labelArea + columnIndex * cellSize;
              const y = topArea + rowIndex * cellSize;
              const opacity = 0.14 + 0.76 * count / maxCount;
              return <g key={`${rowIndex}-${columnIndex}`} data-cell-index={index} onPointerEnter={() => setSelectedIndex(index)} onClick={() => setSelectedIndex(index)}>
                <rect className={rowIndex === columnIndex ? "heatmap-cell diagonal" : "heatmap-cell off-diagonal"} x={x + 1} y={y + 1} width={cellSize - 2} height={cellSize - 2} rx={5} opacity={opacity} />
                <text className="heatmap-value" x={x + cellSize / 2} y={y + cellSize / 2 - (ratio === null ? -4 : 2)} textAnchor="middle">{count}</text>
                {ratio !== null ? <text className="heatmap-percent" x={x + cellSize / 2} y={y + cellSize / 2 + 15} textAnchor="middle">{(ratio * 100).toFixed(1)}%</text> : null}
              </g>;
            }))}
          </svg>
          {selectedRow !== null && selectedColumn !== null && selectedCount !== null ? <ChartTooltip xPercent={(labelArea + selectedColumn * cellSize + cellSize / 2) / width * 100} yPercent={(topArea + selectedRow * cellSize + cellSize / 2) / height * 100} lines={[{ label: "Actual", value: artifact.labels[selectedRow] }, { label: "Predicted", value: artifact.labels[selectedColumn] }, { label: "Count", value: String(selectedCount) }, ...(selectedRatio === null ? [] : [{ label: "Ratio", value: `${(selectedRatio * 100).toFixed(2)}%` }])]} /> : null}
        </div>
      </div>
      {selectedRow !== null && selectedColumn !== null && selectedCount !== null ? <p className="chart-keyboard-summary">Actual {artifact.labels[selectedRow]} → Predicted {artifact.labels[selectedColumn]}：{selectedCount}{selectedRatio === null ? "" : `（${(selectedRatio * 100).toFixed(2)}%）`}</p> : <p className="chart-keyboard-summary">聚焦热力图后，可用方向键检查每个单元格。</p>}
    </ChartFrame>
  );
}

function shortLabel(label: string, mode: "standard" | "compact"): string {
  const limit = mode === "compact" ? 10 : 14;
  return label.length > limit ? `${label.slice(0, limit - 1)}…` : label;
}
