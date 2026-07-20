import { Activity, ArrowLeft } from "lucide-react";

import type { PageKey } from "../app/App";
import { PageHeader } from "../components/PageHeader";

type Props = {
  navigate: (page: PageKey) => void;
};

export function TimeSeriesPlaceholderPage({ navigate }: Props) {
  return (
    <section className="page-stack">
      <PageHeader title="Time Series Placeholder Page" description="时间序列建模将在后续版本支持。" />

      <section className="placeholder-card">
        <div className="placeholder-icon">
          <Activity size={28} />
        </div>
        <div>
          <h2>Time Series AutoML 暂未开放</h2>
          <p>当前 P0.5 仅开放 Feature Table AutoML 主流程，时间序列实验不会进入 Feature Table Setup。</p>
          <ul>
            <li>连续信号切窗</li>
            <li>标签对齐</li>
            <li>序列特征工程</li>
            <li>时间序列模型训练</li>
          </ul>
        </div>
      </section>

      <button className="secondary-button" type="button" onClick={() => navigate("home")}>
        <ArrowLeft size={16} />
        返回首页
      </button>
    </section>
  );
}
