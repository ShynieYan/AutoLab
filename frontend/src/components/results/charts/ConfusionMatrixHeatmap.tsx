import { useState, type CSSProperties } from "react";

import type { ConfusionMatrixArtifact } from "../../../types/p0";
import { ChartEmptyState } from "./ChartEmptyState";
import { ChartFrame } from "./ChartFrame";
import { confusionHeatmapMode, matrixDimensionsValid } from "./chartMath";

export function ConfusionMatrixHeatmap({ artifact }: { artifact: ConfusionMatrixArtifact }) {
  const mode = confusionHeatmapMode(artifact.labels.length);
  const valid = matrixDimensionsValid(artifact.labels, artifact.matrix, artifact.normalized_matrix);
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);
  if (!valid) return <ChartFrame title="混淆矩阵" description="行表示真实类别，列表示预测类别。"><ChartEmptyState message="混淆矩阵维度异常，热力图不可用。" /></ChartFrame>;
  if (mode === "hidden") return <ChartFrame title="混淆矩阵" description="行表示真实类别，列表示预测类别。"><ChartEmptyState message="类别数量达到20或更多，热力图已隐藏，请查看数字表和详细类别指标。" /></ChartFrame>;

  const size = artifact.labels.length;
  const binary = size === 2;
  const coordinateStyle = { "--matrix-columns": size } as CSSProperties;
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
    <ChartFrame title="混淆矩阵" description="" className="confusion-chart" footer={selectedRow !== null && selectedColumn !== null && selectedCount !== null ? <p className="chart-keyboard-summary">真实类别 {artifact.labels[selectedRow]} → 预测类别 {artifact.labels[selectedColumn]}：{selectedCount}{selectedRatio === null ? "" : `（行内占比 ${(selectedRatio * 100).toFixed(2)}%）`}</p> : <p className="chart-keyboard-summary">聚焦热力图后，可用方向键检查每个单元格。</p>}>
      <div className={`confusion-coordinate-scroll ${mode}`}>
        <div className={`confusion-coordinate-system ${mode} ${binary ? "binary" : ""}`} style={coordinateStyle}>
          <div className="confusion-x-axis-title">预测类别</div>
          <div className="confusion-column-labels">{artifact.labels.map((label) => <span key={`column-${label}`} title={label}>{shortLabel(label, mode, binary ? 6 : undefined)}</span>)}</div>
          <div className="confusion-y-axis-title">真实类别</div>
          <div className="confusion-row-labels">{artifact.labels.map((label) => <span key={`row-${label}`} title={label}>{shortLabel(label, mode)}</span>)}</div>
          <div className="confusion-matrix-grid" role="grid" tabIndex={0} aria-label={`${size}类混淆矩阵热力图，行是真实类别，列是预测类别`} onKeyDown={(event) => { if (event.key.startsWith("Arrow")) { event.preventDefault(); moveSelection(event.key); } }} onFocus={() => setSelectedIndex((value) => value ?? 0)}>
            {artifact.matrix.flatMap((row, rowIndex) => row.map((count, columnIndex) => {
              const index = rowIndex * size + columnIndex;
              const ratio = artifact.normalized_matrix?.[rowIndex][columnIndex] ?? null;
              const opacity = 0.14 + 0.76 * count / maxCount;
              const tooltip = `真实类别 ${artifact.labels[rowIndex]} · 预测类别 ${artifact.labels[columnIndex]} · 数量 ${count}${ratio === null ? "" : ` · 行内占比 ${(ratio * 100).toFixed(2)}%`}`;
              return <div key={`${rowIndex}-${columnIndex}`} role="gridcell" aria-label={tooltip} className={`confusion-matrix-cell ${rowIndex === columnIndex ? "diagonal" : "off-diagonal"} ${selectedIndex === index ? "selected" : ""}`} style={{ "--cell-opacity": opacity } as CSSProperties} data-cell-index={index} onPointerEnter={() => setSelectedIndex(index)} onClick={() => setSelectedIndex(index)} title={tooltip}>
                <strong>{count}</strong>{ratio !== null ? <span>{(ratio * 100).toFixed(1)}%</span> : null}
              </div>;
            }))}
          </div>
        </div>
      </div>
    </ChartFrame>
  );
}

function shortLabel(label: string, mode: "standard" | "compact", explicitLimit?: number): string {
  const limit = explicitLimit ?? (mode === "compact" ? 10 : 14);
  return label.length > limit ? `${label.slice(0, limit - 1)}…` : label;
}
