import { Check } from "lucide-react";

import type { SetupStage } from "../../types/setupV2";

const stages: Array<{ key: SetupStage; label: string }> = [
  { key: "analysis", label: "1. 数据分析" },
  { key: "settings", label: "2. 实验设置" }
];

export function SetupStageNav({ current, enabled, onChange }: { current: SetupStage; enabled: SetupStage[]; onChange: (stage: SetupStage) => void }) {
  const currentIndex = stages.findIndex((stage) => stage.key === current);
  return (
    <nav className="setup-stage-nav" aria-label="实验设计阶段">
      {stages.map((stage, index) => {
        const available = enabled.includes(stage.key);
        const completed = index < currentIndex;
        return (
          <button key={stage.key} type="button" className={stage.key === current ? "active" : completed ? "completed" : ""} disabled={!available} onClick={() => onChange(stage.key)}>
            <span>{completed ? <Check size={14} /> : index + 1}</span>
            {stage.label.replace(/^\d\.\s/, "")}
          </button>
        );
      })}
    </nav>
  );
}
