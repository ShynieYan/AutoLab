import type { ConfusionMatrixArtifact } from "../../types/p0";
import { confusionMatrixRows, isRenderableConfusionMatrix } from "./evaluationPresentation";

export function ConfusionMatrixTable({ artifact }: { artifact: ConfusionMatrixArtifact }) {
  if (artifact.labels.length > 20) {
    return <p className="evaluation-inline-state">类别超过20个，完整混淆矩阵请通过详细Artifact查看。</p>;
  }
  if (!isRenderableConfusionMatrix(artifact)) {
    return <p className="evaluation-inline-state danger">混淆矩阵维度异常，当前无法安全展示。</p>;
  }
  return (
    <div className="table-wrap studio-table-card evaluation-table">
      <table>
        <caption>行表示真实类别（Actual），列表示预测类别（Predicted）</caption>
        <thead>
          <tr>
            <th scope="col">Actual \ Predicted</th>
            {artifact.labels.map((label) => <th scope="col" key={label}>{label}</th>)}
          </tr>
        </thead>
        <tbody>
          {confusionMatrixRows(artifact).map((row, rowIndex) => (
            <tr key={row.actualLabel}>
              <th scope="row">{row.actualLabel}</th>
              {row.predictedValues.map((value, columnIndex) => <td key={`${rowIndex}-${columnIndex}`}>{value}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
