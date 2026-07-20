import { ChevronDown } from "lucide-react";
import { useState } from "react";

type YamlPreviewProps = {
  title?: string;
  yaml: string;
};

export function YamlPreview({ title = "查看 experiment_plan.yaml", yaml }: YamlPreviewProps) {
  const [open, setOpen] = useState(false);

  return (
    <section className="yaml-preview">
      <button className="yaml-toggle" type="button" onClick={() => setOpen((value) => !value)}>
        <span>{title}</span>
        <ChevronDown size={16} className={open ? "rotated" : ""} />
      </button>
      {open ? <pre className="code-block light">{yaml}</pre> : null}
    </section>
  );
}

