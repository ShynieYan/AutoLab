# Reusable AutoLab frontend prompt

```text
请使用 $autolab-frontend-consistency 对 AutoLab 的【页面/组件名称】进行前端修改。

目标：
【描述需要改善的信息层级、布局或展示问题】

允许：前端组件组织、布局、CSS、文案、状态展示和必要的前端测试。

禁止：修改后端、API、Agent V2、DeepSeek、Policy Gate、Validator/Compiler、训练算法、路由、保存、锁定、轮询、下载和业务状态；新增或删除业务功能；恢复 AI 下一步建议、智能结论、手动 LLM 建议入口或聊天式解读；大范围 CSS 重写、复杂动画、GSAP、暗黑主题和品牌重设计；commit、tag、push。

延续白色主表面、浅蓝灰背景、细边框、轻阴影和现有青绿色主色。保持工程控制台风格、统一标题与表单、紧凑 Badge、明确按钮层级、等宽数字、默认折叠高级证据，并保证小屏不横向溢出。

执行前检查当前实现、测试和相邻页面模式。如果建议会改变业务逻辑或产生状态矛盾，先讨论。

执行 npm test、npm run typecheck、npm run build、git diff --check。

完成后说明修改内容、文件、未改功能、后端改动、测试、人工验收、限制和是否建议临时冻结。
```
