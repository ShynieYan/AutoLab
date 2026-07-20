import { Check } from "lucide-react";

import type { PageKey } from "../app/App";
import { useWorkflow } from "../stores/useWorkflow";

type StepKey = "feature" | "plan" | "run" | "results";

type StepPillsProps = {
  current: StepKey;
  navigate: (page: PageKey) => void;
};

const steps: Array<{ key: StepKey; label: string }> = [
  { key: "feature", label: "实验设计" },
  { key: "plan", label: "详细方案" },
  { key: "run", label: "运行" },
  { key: "results", label: "结果" }
];

export function StepPills({ current, navigate }: StepPillsProps) {
  const { dataset, lifecycle, plan, runStatus, result } = useWorkflow();
  const currentIndex = steps.findIndex((step) => step.key === current);
  const reachedIndex = result || runStatus?.status === "completed" || runStatus?.status === "failed" ? 3 : runStatus ? 2 : plan ? 1 : dataset ? 0 : -1;

  function isAvailable(step: StepKey) {
    if (step === "feature") return true;
    if (step === "plan") return Boolean(plan);
    if (step === "run") return Boolean(runStatus);
    if (step === "results") return Boolean(runStatus || result);
    return Boolean(dataset);
  }

  return (
    <div className="step-pills" aria-label="Experiment steps">
      {steps.map((step, index) => {
        const active = step.key === current && lifecycle === "Draft";
        const completed = isAvailable(step.key) && (index < currentIndex || index < reachedIndex || (lifecycle === "Finished" && index <= reachedIndex));
        const enabled = active || completed || isAvailable(step.key);
        return (
          <button
            key={step.key}
            className={`step-pill ${active ? "active" : ""} ${completed ? "completed" : ""}`}
            type="button"
            disabled={!enabled}
            onClick={() => enabled && navigate(step.key)}
          >
            <span>{completed ? <Check size={14} /> : index + 1}</span>
            {step.label}
          </button>
        );
      })}
    </div>
  );
}
