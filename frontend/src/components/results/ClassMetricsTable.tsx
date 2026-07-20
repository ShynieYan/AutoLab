import type { ClassMetricItem } from "../../types/p0";
import { formatEvaluationMetric } from "./evaluationPresentation";

export function ClassMetricsTable({ metrics }: { metrics: ClassMetricItem[] }) {
  if (!metrics.length) return <p className="evaluation-inline-state">暂无逐类别指标。</p>;
  return (
    <div className="table-wrap studio-table-card evaluation-table">
      <table>
        <thead><tr><th>类别</th><th>Precision</th><th>Recall</th><th>F1</th><th>Support</th></tr></thead>
        <tbody>
          {metrics.map((item) => (
            <tr key={item.label}>
              <th scope="row">{item.label}</th>
              <td>{item.precision === null ? "-" : formatEvaluationMetric(item.precision)}</td>
              <td>{item.recall === null ? "-" : formatEvaluationMetric(item.recall)}</td>
              <td>{item.f1 === null ? "-" : formatEvaluationMetric(item.f1)}</td>
              <td>{item.support}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
