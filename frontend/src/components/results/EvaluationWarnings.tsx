import { AlertTriangle, Info } from "lucide-react";

import type { EvaluationWarning } from "../../types/p0";
import { evaluationWarningMessage, warningTone } from "./evaluationPresentation";

type WarningItem = Pick<EvaluationWarning, "code"> & Partial<Pick<EvaluationWarning, "severity">>;

export function EvaluationWarnings({ warnings }: { warnings: WarningItem[] }) {
  if (!warnings.length) return <p className="evaluation-no-warning">未发现扩展评估警告。</p>;
  return (
    <ul className="evaluation-warning-list" aria-label="评估警告">
      {warnings.map((warning, index) => {
        const tone = warningTone(warning.severity);
        const Icon = tone === "info" ? Info : AlertTriangle;
        return (
          <li key={`${warning.code}-${index}`} className={tone}>
            <Icon size={16} aria-hidden="true" />
            <span>{evaluationWarningMessage(warning.code)}</span>
          </li>
        );
      })}
    </ul>
  );
}
