import type { ReactNode } from "react";

type AuroraBackgroundProps = {
  children: ReactNode;
};

export function AuroraBackground({ children }: AuroraBackgroundProps) {
  return (
    <div className="aurora-background">
      <div className="aurora-gradient aurora-gradient-one" />
      <div className="aurora-gradient aurora-gradient-two" />
      <div className="aurora-gradient aurora-gradient-three" />
      <div className="aurora-grid" />
      <div className="aurora-content">{children}</div>
    </div>
  );
}
