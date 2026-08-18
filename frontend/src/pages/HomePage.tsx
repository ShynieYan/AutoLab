import { ArrowUpRight, Table2 } from "lucide-react";

import type { PageKey } from "../app/App";
import { structuredTableProductEntry } from "../components/home/productEntry";
import { AuroraBackground } from "../components/ui/AuroraBackground";
import { workflowStore } from "../stores/workflowStore";

export function HomePage({ navigate }: { navigate: (page: PageKey) => void }) {
  return (
    <AuroraBackground>
      <section className="home-page studio-home core-console-home">
        <header className="home-hero">
          <span className="studio-kicker">AutoLab · Agent 自动优化</span>
          <h1>自动优化算法实验</h1>
          <p>上传结构化数据，设定目标和预算，由 Agent 建立基线并持续优化。</p>
        </header>
        <div className="studio-home-grid unified-entry-grid single-entry-grid">
          <button className="studio-entry-card unified-table-entry" type="button" aria-label="新建结构化表格自动优化任务" onClick={() => { workflowStore.reset(); navigate(structuredTableProductEntry.destination); }}>
            <div className="studio-card-top">
              <span className="studio-icon table"><Table2 size={30} /></span>
              <ArrowUpRight size={20} />
            </div>
            <div className="studio-card-body">
              <span className="studio-eyebrow">结构化表格 · 自动优化</span>
              <h2>{structuredTableProductEntry.label}</h2>
              <p>完成数据分析与方案确认后，由 Agent 自动建立 Baseline、评估结果并迭代优化。</p>
            </div>
            <div className="studio-entry-footer">
              <div className="studio-tag-row"><span>数据分析</span><span>多轮优化</span><span>最佳模型</span></div>
              <span className="home-entry-action">开始配置实验<ArrowUpRight size={17} /></span>
            </div>
          </button>
        </div>
      </section>
    </AuroraBackground>
  );
}
