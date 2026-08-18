# AutoLab frontend design rules

## Product character

AutoLab is a structured-tabular AutoML and Agent optimization platform for algorithm engineers. The interface should resemble a calm engineering console, not an AI chat assistant or marketing landing page.

Use white surfaces, a light blue-gray canvas, the existing teal primary color, thin neutral borders, restrained shadows, moderate information density, and factual Chinese copy. Avoid heavy gradients, glow, glassmorphism, oversized icons, conversational AI framing, and unsupported conclusions.

## Layout and hierarchy

Use a stable maximum page width and consistent gutters. A page should usually read in this order:

1. kicker, title, short description;
2. current mode or status context when needed;
3. primary summary or core form;
4. supporting sections;
5. advanced evidence disclosures;
6. bottom action bar with the primary action at right.

Keep section numbering stable. Same-level headings must share font size, weight, line height, indentation, and spacing. Do not mix default `legend`, heading, and label rendering for peer sections.

## Components

### Cards

- Use one outer border and at most one subtle shadow.
- Keep internal summary cells flat; divide them with thin borders, not nested shadows.
- Use consistent padding and equal-height peers.

### Forms

- Use `label → control → helper` consistently.
- Keep input and select heights equal.
- Use two equal columns on desktop and one column on narrow screens.
- Do not let helper text shift peer control alignment.
- Distinguish configurable controls from read-only explanations.

### Selection controls

- Use native radio semantics for single selection even when styled as a compact square check.
- Make the whole option clickable.
- Use a small indicator, light selected background, primary border, and subtle hover.
- Never use a large blue checkbox or circle as the main visual element.

### Disclosures

- Prefer native `details/summary` semantics where suitable.
- Hide browser markers and show a small right-side chevron.
- Keep raw JSON, matrices-as-tables, provenance, Policy Gate, Compiler/Validator, and long technical evidence collapsed by default.

### Tables

- Put high-value identity and outcome fields first.
- Show experiment name, short Run ID, and time at distinct levels.
- Use tabular figures and right alignment for comparable numeric values.
- Remove columns that do not support quick decisions; keep their data in detail/audit views.
- Use stable row height and restrained hover.
- Convert to labelled mobile cards or use deliberate scrolling; never allow accidental page overflow.

### Status and buttons

- Use compact, consistent semantic badges for running, completed, failed, locked, recommended, and unsupported states.
- Use one primary button per stage. Secondary actions use outline or text treatment.
- Disabled actions must explain why.

## Page patterns

### Experiment design and settings

- Structure as numbered engineering configuration sections.
- Keep Target, Metric, Validation, model scope, budget, and resource limits visually primary.
- Treat optimization strength as the budget template. Show Round/Trial inputs only for custom strength.
- Keep runtime and deployment constraints separate.
- Put authorization, expert/debug execution, and stop-rule explanation in Advanced Settings.

### Plan detail

- Lead with experiment summary, Target, Metric, Validation, model scope, executability, and confirmation.
- Treat field sources, lock reasons, and capability evidence as secondary.
- Keep immutable-snapshot explanation lightweight near the confirmation action.

### Run

- Lead with status, Round, current best model/metric, Trial usage, elapsed time, and stop/continue reason.
- Keep six phases compact and default to the current/latest round summary.
- Fold historical rounds, DeepSeek Proposal, Policy Gate, deltas, technical logs, and decisions into advanced evidence.
- On completion, make “查看实验结果” the sole primary continuation action at bottom right.

### Results

- Preserve the four business tabs.
- Conclusion: emphasize best model, primary metric, target status, and stop reason.
- Evaluation: leaderboard first, best model emphasized, other models weakened/collapsed, data table collapsed.
- Delivery: keep report, model package, deployment validation, and code Preview in sequence; state safety boundaries.
- Audit: show summary first and raw technical evidence collapsed; DeepSeek is audit evidence, not an advice page.

### Experiment center

- Optimize for experiment identification and navigation.
- Prefer experiment, dataset, status, best result, creation time, and action.
- Avoid low-value mode columns when mode remains available in details/audit.
- Give running/completed/failed views contextual titles and empty states without changing filter routes.

### Settings

- Lead with the actually effective mode.
- Explain rule optimization and DeepSeek-assisted optimization as two distinct modes.
- Separate provider configuration, connection state, effective mode, and privacy boundary.
- Never show “connection available” and “fallback to rule mode” as contradictory simultaneous conclusions.

## Copy, responsive behavior, and accessibility

- Translate stable internal values to product Chinese; use safe fallback text for unknown values.
- Never invent missing metrics, results, recommendations, or evidence.
- Cover loading, empty, error, disabled, locked, running, completed, failed, unsupported, and evidence-missing states.
- Preserve keyboard operation and visible focus.
- Use `radiogroup`, radio semantics, `aria-checked`, `aria-expanded`, and `aria-controls` correctly.
- Keep helper text readable and preserve `prefers-reduced-motion`.
- Verify narrow widths do not overflow.

## Regression boundaries

Visual changes must not alter request/response payloads, backend fields, Agent V2, DeepSeek adoption, Policy Gate, Validator, Compiler, training, Plan confirmation, Run polling, locking, result navigation, downloads, settings saving, Results tab structure, or historical routing.
