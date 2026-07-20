import { Bot, SlidersHorizontal, UserCog } from "lucide-react";

import type { ControlMode } from "../../types/setupV2";
import { controlModeGuidance, controlModeOptions } from "./setupPresentation";

const icons = { ai_auto: Bot, hybrid: SlidersHorizontal, expert: UserCog };

export function ControlModeSelector({ value, onChange }: { value: ControlMode; onChange: (mode: ControlMode) => void }) {
  const guidance = controlModeGuidance[value];
  return (
    <fieldset className="control-mode-fieldset">
      <legend>实验控制方式</legend>
      <p>选择哪些设置由你决定、哪些设置交给 AutoLab。该选择不会改变已经确认的数据语义。</p>
      <div className="control-mode-grid">
        {controlModeOptions.map((option) => {
          const Icon = icons[option.value];
          return (
            <label key={option.value} className={value === option.value ? "selected" : ""}>
              <input type="radio" name="control-mode" value={option.value} checked={value === option.value} onChange={() => onChange(option.value)} />
              <Icon size={20} /><span><strong>{option.title}</strong><small>{option.description}</small></span>
            </label>
          );
        })}
      </div>
      <div className="studio-alert info control-mode-guidance" role="status"><strong>{guidance.title}</strong><p>{guidance.description}</p></div>
    </fieldset>
  );
}
