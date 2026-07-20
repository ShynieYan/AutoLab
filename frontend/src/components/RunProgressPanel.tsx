import type { ExperimentRunStatus } from "../types/p0";

type RunProgressPanelProps = {
  status: ExperimentRunStatus;
};

const phases = ["数据", "训练", "搜索", "评估"];

export function RunProgressPanel({ status }: RunProgressPanelProps) {
  const completed = status.status === "completed";

  return (
    <section className="run-progress-panel">
      <div className="phase-grid">
        {phases.map((phase, index) => (
          <div key={phase} className={`phase-card ${completed || index < 3 ? "done" : ""} ${index === 2 && !completed ? "active" : ""}`}>
            <span>0{index + 1}</span>
            <strong>{phase}</strong>
          </div>
        ))}
      </div>
      <div className="progress-track">
        <div className="progress-fill" style={{ width: completed ? "100%" : "68%" }} />
      </div>
    </section>
  );
}
