import { ArrowUpRight, Table2 } from "lucide-react";

import type { PageKey } from "../app/App";
import { structuredTableProductEntry } from "../components/home/productEntry";
import { AuroraBackground } from "../components/ui/AuroraBackground";
import { workflowStore } from "../stores/workflowStore";

export function HomePage({ navigate }: { navigate: (page: PageKey) => void }) {
  return (
    <AuroraBackground>
      <section className="home-page studio-home">
        <header className="home-hero">
          <span className="studio-kicker">AutoLab 工作台</span>
          <h1>算法实验工作台</h1>
          <p>从结构化数据开始一次可确认、可运行、可复现的实验。</p>
        </header>
        <div className="studio-home-grid unified-entry-grid single-entry-grid">
          <button className="studio-entry-card unified-table-entry" type="button" onClick={() => { workflowStore.reset(); navigate(structuredTableProductEntry.destination); }}>
            <div className="studio-card-top">
              <span className="studio-icon table"><Table2 size={30} /></span>
              <ArrowUpRight size={20} />
            </div>
            <div className="studio-card-body">
              <span className="studio-eyebrow">结构化表格 AutoML</span>
              <h2>{structuredTableProductEntry.label}</h2>
              <p>上传特征表数据，完成数据分析、实验设计与详细方案确认，再选择运行当前方案或启动自主优化。</p>
            </div>
            <div className="studio-tag-row"><span>数据分析</span><span>可解释方案</span><span>真实模型训练</span></div>
          </button>
        </div>
      </section>
    </AuroraBackground>
  );
}
