---
name: autolab-frontend-consistency
description: Preserve AutoLab's established engineering-console frontend style when adding, changing, reviewing, or polishing React pages and components. Use for AutoLab UI layout, typography, forms, cards, tables, status badges, disclosures, responsive behavior, Chinese copy, Run/Results/Setup/Plan/History/Settings visual changes, and presentation-only refactors that must not alter backend, API, Agent, DeepSeek, training, routing, persistence, or business behavior.
---

# AutoLab Frontend Consistency

## Apply the workflow

1. Inspect the target component, its tests, nearby page patterns, and existing CSS tokens before editing.
2. Separate presentation changes from behavior changes. Stop and discuss any request that would alter data, state transitions, routing, persistence, API payloads, Agent decisions, or training results.
3. Reuse the current page language and design primitives. Prefer a local incremental change over a new CSS architecture or component rewrite.
4. Implement one clear hierarchy: page context, primary summary, core content, advanced evidence, bottom action.
5. Preserve accessibility, responsive behavior, reduced motion, loading/error/empty/disabled states, and existing interaction semantics.
6. Add or update regression tests for the intended visual structure and protected behavior.
7. Run `npm test`, `npm run typecheck`, `npm run build`, and `git diff --check`. Run backend tests only if backend files changed unexpectedly.

## Enforce visual rules

- Use white primary surfaces on a light blue-gray page background.
- Use thin borders, restrained shadows, modest radii, and minimal gradients.
- Keep typography professional and compact. Use consistent section titles, descriptions, labels, helpers, and tabular figures.
- Make text and data the visual focus. Avoid large selection circles, oversized icons, glass effects, decorative glow, chat bubbles, and broad color blocks.
- Use one primary action per stage. Put terminal or continuation actions at the bottom right.
- Use compact status badges with consistent size and semantic colors.
- Make desktop forms stable grids with equal control heights; collapse to one column without horizontal overflow.
- Make tables easy to scan: clear name/ID/time hierarchy, right-align numeric columns, avoid low-value columns, and provide mobile cards or controlled scrolling.
- Keep advanced evidence in accessible disclosures. Hide native summary markers and use a small right-side chevron.
- Keep Chinese copy concise, factual, and engineering-oriented. Do not expose raw internal enums when a stable product label exists.

## Preserve product boundaries

- Keep Results as four tabs: 实验结论 / 模型评估 / 实验交付 / 运行记录与审计.
- Keep Agent and DeepSeek evidence auditable but subordinate to the task summary.
- Do not restore AI 下一步建议、智能结论、手动 LLM 优化建议入口、聊天式结果解读或复现任务入口.
- Do not claim production readiness, target-device validation, RAM measurement, or medical-device validation without backend evidence.
- Do not change Plan/Confirmed Plan, Run polling, locking, downloads, settings persistence, API contracts, or historical routes during visual work.
- Do not add animation frameworks, dark mode, brand redesign, or large layout-system rewrites.

## Read detailed guidance selectively

- Read [references/design-rules.md](references/design-rules.md) for component and page-specific rules.
- Read [references/prompt-template.md](references/prompt-template.md) when preparing a reusable implementation prompt or acceptance checklist.

## Report completion

State the visual outcome, changed pages and files, protected behavior, backend-change status, test results, manual acceptance path, known limitations, and whether the work is ready for temporary freeze. Never commit, tag, or push unless explicitly authorized.
