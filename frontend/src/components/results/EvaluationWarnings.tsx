import { AlertTriangle, Info } from "lucide-react";

import type { EvaluationWarning } from "../../types/p0";
import { deduplicateEvaluationWarnings, evaluationWarningMessage, warningTone } from "./evaluationPresentation";

type WarningItem = Pick<EvaluationWarning, "code"> & Partial<Pick<EvaluationWarning, "message" | "severity">>;

export function EvaluationWarnings({ warnings }: { warnings: WarningItem[] }) {
  if (!warnings.length) return <p className="evaluation-no-warning">未发现扩展评估警告。</p>;
  const uniqueWarnings = deduplicateEvaluationWarnings(warnings);
  return (
    <ul className="evaluation-warning-list" aria-label="评估警告">
      {uniqueWarnings.map((warning) => {
        const tone = warningTone(warning.severity);
        const Icon = tone === "info" ? Info : AlertTriangle;
        return (
          <li key={warning.code} className={tone}>
            <Icon size={16} aria-hidden="true" />
            <span>{evaluationWarningMessage(warning.code, warning.message)}</span>
          </li>
        );
      })}
    </ul>
  );
}
