# P0 Feature Inventory and User Guide

This document describes the current P0 implementation as observed in the frontend and backend code. It does not treat PRD-only plans as implemented behavior.

## 1. P0 Actual Feature Inventory

### HomePage

| Item | Current status | Evidence |
| --- | --- | --- |
| Home shell with Aurora background | Implemented UI | `frontend/src/pages/HomePage.tsx` |
| Feature Table AutoML entry card | Implemented UI | Click navigates to `feature` page in memory |
| Time Series AutoML entry card | UI placeholder entry | Click navigates to placeholder page |
| Actual experiment creation from Home | Not implemented | Home only changes in-memory page state |
| Real project/history loading | Not implemented | No backend call from Home |

### Sidebar

| Item | Current status | Evidence |
| --- | --- | --- |
| Persistent left sidebar layout | Implemented UI | `ChatSidebar` rendered by `AppShell` |
| Brand/Home navigation | Implemented UI | Brand button navigates to `home` |
| New experiment button | Implemented UI | Navigates to `home`; does not create a record |
| Search box | UI placeholder | Input has no handler/search API |
| Dataset Library row | UI placeholder | Navigates to `feature`; no dataset library implementation |
| Running/completed/recent experiment lists | Mock UI | Hard-coded arrays in `ChatSidebar.tsx` |
| Settings navigation | Implemented UI | Navigates to Settings page |
| P0 Mock Mode label | UI indicator | Static label |

### Feature Table Setup

| Item | Current status | Evidence |
| --- | --- | --- |
| File picker for `.csv`, `.xlsx`, `.xls`, `.mat` | Implemented UI | File input in `FeatureExperimentPage.tsx` |
| Dataset preview API call | Mock implementation | POST `/api/datasets/preview` ignores file content and returns fixed summary |
| Dataset summary cards | Mock data display | Shows fixed rows/columns/columns from backend |
| Column summary table | Mock data display | Uses backend fixed `column_summaries` |
| Target selector | Implemented UI | Options come from mock column summaries |
| Default target candidate | Mock recommendation | Backend returns `sleep_stage` |
| Feature mode: all/manual | Implemented UI | Manual selection stored in memory |
| Group selector | Implemented UI | Options come from mock column summaries |
| Default group candidate | Mock recommendation | Backend returns `subject_id` |
| Metric selector | Implemented UI | Submitted to planner, but planner ignores actual value |
| Validation selector | Implemented UI | Submitted to planner, but planner returns fixed mock recommendation |
| Budget selector | Implemented UI | Quick/Standard selectable; Deep disabled |
| Advanced options | Implemented UI | Model preference, deployment constraint, memory, notes |
| Save draft | Not implemented | No save button/API |
| Real parsing of uploaded data | Not implemented | Backend does not read uploaded file bytes |

### Agent Plan

| Item | Current status | Evidence |
| --- | --- | --- |
| Plan preview API call | Mock implementation | POST `/api/planner/preview` returns fixed plan id/source/models |
| Dataset overview | Mock/derived UI | Uses mock dataset plus draft selections |
| Task type selector | UI-only editable | Local state only; changes are not persisted to backend/run |
| Metric selector | UI-only editable | Local state only |
| Validation selector | UI-only editable | Local state only |
| Candidate model cards | UI-only editable | Remove/add model only changes local page state |
| Add fallback model | UI-only editable | Adds `Gradient Boosting` locally |
| Planner details panel | Mock implementation | Shows `planner_source: mock` and warning count |
| YAML preview display | Not implemented in UI | Backend returns `yaml_preview`, but page does not render it |
| Real RuleBasedPlanner | Not implemented | Backend route returns static mock plan |
| LLM planner / fallback | Not implemented | No LLM call or fallback logic |
| Plan validation | Not implemented | No validator; only hard-coded warnings |

### Run

| Item | Current status | Evidence |
| --- | --- | --- |
| Start experiment button from Agent Plan | Mock implementation | POST `/api/experiments/run` returns `running` fixed status |
| Polling status | Mock implementation | One-second timeout calls status endpoint |
| Completion state | Mock implementation | GET status always returns `completed` |
| Progress display | Mock UI | 68% while running, 100% when completed |
| Current model/stage/trial/fold | Mock UI | Fixed values and fallback display strings |
| Logs | Mock implementation | Backend fixed lines plus frontend fallback lines |
| Pause/stop/retry | Not implemented | No controls |
| Real training | Not implemented | Backend explicitly says no real training |

### Results

| Item | Current status | Evidence |
| --- | --- | --- |
| Result summary loading | Mock implementation | GET `/api/results/{experiment_id}` returns fixed summary |
| Overview tab | Mock implementation | Shows fixed best/deployment model and current in-memory draft/plan |
| Leaderboard tab | Mock implementation | Fixed three-row ranking |
| Disabled save final model button | UI placeholder | Disabled button in Leaderboard |
| Model Details tab | UI placeholder | Generic "future version" empty state |
| Predictions tab | UI placeholder | Generic "future version" empty state |
| Configuration tab | UI placeholder with mock filenames | Shows fixed config file names |
| Report tab | UI placeholder | Generic "future version" empty state |
| HTML report generation | Not implemented | No report API/files |
| Model export/final model save | Not implemented | Button disabled; no backend route |

### Time Series Placeholder

| Item | Current status | Evidence |
| --- | --- | --- |
| Placeholder page | UI placeholder | Lists planned signal modalities and future capabilities |
| Back to Home | Implemented UI | Button navigates to `home` |
| Any time series upload/training | Not implemented | No API or form |

### Settings

| Item | Current status | Evidence |
| --- | --- | --- |
| Settings page form | Implemented UI placeholder | Agent mode/provider/base URL/API key/model/temp/timeout fields |
| Load settings | Mock implementation | GET `/api/settings` returns defaults |
| Edit settings in form | UI-only | Local React state only |
| Test connection | Mock implementation | POST `/api/settings/test-connection` returns placeholder message |
| Persist settings | Not implemented | No save API; refresh loses edits |
| Real provider call | Not implemented | Backend says provider was not contacted |

## 2. P0 Complete User Guide

### 2.1 Start frontend and backend

Recommended one-command startup from the project root:

```bash
python run_autolab.py
```

Current code behavior:

- Backend runs on `http://127.0.0.1:8011`.
- Frontend runs on `http://127.0.0.1:5176`.
- The script creates/uses `backend/.venv`, installs backend requirements if needed, installs frontend dependencies if `node_modules` is missing, starts both servers, and opens the frontend URL.

Manual startup matching current code:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8011
```

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5176
```

Open:

```text
http://127.0.0.1:5176
```

Note: some existing README text mentions port `8010` or frontend port `5173/5175`. The current Vite proxy and startup script use backend `8011` and frontend `5176`.

### 2.2 Enter Home

Open `http://127.0.0.1:5176`. The app starts on Home because `App.tsx` initializes `page` as `home`.

Home has two entry cards:

- `Feature Table AutoML`: click to enter Feature Table Setup.
- `Time Series AutoML`: click to enter a placeholder page.

### 2.3 Create a Feature Table experiment

Click `Feature Table AutoML` on Home, or use the sidebar Dataset Library row. The Feature Table Setup page opens.

### 2.4 Upload a file and what actually happens

Click the upload area and select a `.csv`, `.xlsx`, `.xls`, or `.mat` file. For demo, use:

```text
workspace/demo_data/p0_feature_table_demo.csv
```

Current actual behavior:

- The frontend sends the selected file to `/api/datasets/preview`.
- The backend does not parse the selected file.
- The backend returns a fixed mock dataset summary:
  - `dataset_id`: `mock-dataset-001`
  - `rows`: `240`
  - `columns`: `8`
  - target candidate: `sleep_stage`
  - group candidate: `subject_id`
  - fixed columns including `mean_ppg`, `std_ppg`, `spo2_mean`, `motion_index`
- The UI populates Target, Group, and feature candidates from that mock response.

### 2.5 Fill Target, Features, Group, Metric, Validation, Budget

Target:

- Default is the first mock target candidate, `sleep_stage`.
- You can choose any returned mock column from the dropdown.

Features:

- Default mode is all features except target.
- Manual mode lets you select mock columns manually.
- Manual selections are stored in memory and submitted in the draft.

Group:

- Default is the first mock group candidate, `subject_id`.
- You can clear it or choose another mock column.

Metric:

- Options: auto, F1, Macro F1, Balanced Accuracy, RMSE.
- Current planner mock ignores the selected metric and returns `macro_f1`.

Validation:

- Options: auto, LOSO, Group K-Fold, Stratified K-Fold, K-Fold, Holdout.
- Current planner mock ignores the selected validation and returns `leave_one_subject_out`.

Budget:

- Quick and Standard are selectable.
- Deep is visible but disabled.
- Current run is mock regardless of budget.

Advanced Options:

- Agent automatic model selection or manual model selection.
- Manual model list: Logistic Regression, Decision Tree, Random Forest, SVM, GaussianNB.
- Deployment memory limit input.
- Deployment constraint checkbox.
- Notes textarea.
- These values are submitted to the mock planner, but no real planning/training is performed.

### 2.6 Generate Agent Plan

Click `Generate Plan`. The frontend submits the draft to `/api/planner/preview`, stores the returned plan in the in-memory workflow store, and navigates to Agent Plan.

Current planner response is mock:

- `planner_source`: `mock`
- `task_type`: `multiclass_classification`
- `recommended_metric`: `macro_f1`
- `validation_strategy`: `leave_one_subject_out`
- candidate models: Logistic Regression, Decision Tree, Random Forest, SVM, GaussianNB
- warning: P0 mock plan, no real data analysis, training, or LLM call

### 2.7 What can be modified in Agent Plan

Current editable controls on Agent Plan:

- Task type: Classification / Regression
- Primary Metric
- Validation
- Candidate models: remove existing model cards
- Add `Gradient Boosting`
- Expand/collapse Planner Details

Important limitation: these edits are UI-only local state. They are not sent back to the backend and do not affect the mock run or mock results.

### 2.8 Start Mock Run

Click the primary button on Agent Plan. The frontend calls `/api/experiments/run` with the mock plan id.

Current behavior:

- Backend returns experiment id `mock-exp-001`.
- Initial status is `running`.
- Frontend navigates to Run.
- After one second, frontend polls `/api/experiments/mock-exp-001/status`.
- Backend returns `completed`.
- The page then shows 100% progress and a button to view results.

### 2.9 Enter Mock Results

On the Run page, after completion, click the results button. The Results page calls `/api/results/mock-exp-001`.

Current mock result:

- experiment name: `sleep_stage_mock_experiment`
- task type: `multiclass_classification`
- primary metric: `macro_f1`
- best model: `Random Forest`
- deployment model: `Logistic Regression`
- ranking: Random Forest, Logistic Regression, Decision Tree
- config file names: `experiment_plan.yaml`, `experiment.yaml`, `split_indices.json`

### 2.10 Restart an experiment

The practical P0 restart flow is:

1. Click the sidebar brand or `开启新实验`.
2. Return to Home.
3. Click `Feature Table AutoML`.
4. Upload a file again and regenerate the plan.

Current limitation: there is no explicit reset action. The in-memory workflow store is not cleared when returning Home, so previous dataset/draft/plan/result can remain during the same browser session until replaced by a new upload/plan/run.

### 2.11 Settings current real capability

Settings can:

- Display default mock settings.
- Let you edit form fields in the current page session.
- Send the current form state to `/api/settings/test-connection`.
- Show a mock response saying the provider was not contacted.

Settings cannot:

- Persist values.
- Actually call OpenAI-compatible, Anthropic, or Ollama providers.
- Affect Agent Plan generation.

## 3. P0 Acceptance Checklist

| Check | Acceptance steps | Expected result | Type | Pass condition |
| --- | --- | --- | --- | --- |
| Start app | Run `python run_autolab.py` | Backend `8011` and frontend `5176` start; browser opens | Real startup + mock app | Home is reachable |
| Health API | Open `http://127.0.0.1:8011/health` | JSON includes `status: ok`, `phase: P0` | Real | 2xx response |
| Home page | Open frontend URL | Home shows two entry cards | Real UI | Feature Table and Time Series cards visible |
| Feature entry | Click Feature Table card | Setup page opens | Real UI navigation | Setup form visible |
| File upload | Upload demo CSV | Dataset summary appears | Mock | Shows mock 240 rows and target/group candidates |
| Target default | After upload | Target defaults to `sleep_stage` | Mock | Target dropdown selected |
| Group default | After upload | Group defaults to `subject_id` | Mock | Group dropdown selected |
| Manual features | Switch to manual features and toggle columns | Check chips update | Real UI only | Selected chips change visually |
| Strategy fields | Select metric/validation/budget | Form accepts values | Real UI, mock downstream | Values selectable; Deep disabled |
| Advanced options | Expand Advanced Options | Model/deployment/notes controls appear | Real UI, mock downstream | Controls can be edited |
| Plan generation | Click `Generate Plan` | Agent Plan opens | Mock | Plan page shows dataset/task/model cards |
| Plan edit | Remove a model/add Gradient Boosting | Model card list changes | UI-only | Local card list updates |
| Start run | Click start run on Agent Plan | Run page opens with running status | Mock | Experiment id `mock-exp-001` shown |
| Poll completion | Wait about one second | Run becomes completed | Mock | Progress reaches 100%; results button appears |
| Results overview | Click results button | Results page loads summary | Mock | Best model is Random Forest |
| Leaderboard | Open Leaderboard tab | Three-row ranking appears | Mock | Ranking table visible |
| Placeholder tabs | Open Model Details/Predictions/Report | Empty future-version state appears | Placeholder | No crash; placeholder visible |
| Time Series | Click Time Series from Home | Placeholder page opens | Placeholder | Future capability list visible |
| Settings load | Open Settings | Default settings form appears | Mock | Provider defaults to `rule_based` |
| Settings test | Click test connection | Warning message says provider was not contacted | Mock | Message appears |

## 4. Known Limitations

- Data upload is not real parsing. The backend receives an `UploadFile` but does not read file content; every file gets the same mock summary.
- CSV/Excel/MAT format support is only UI/API-shape support in P0.
- Page refresh does not preserve workflow state. State lives in an in-memory module store, not local storage, URL state, or backend persistence.
- Direct URL access is not meaningful for workflow pages. The app has no router; all browser paths serve the same app, and internal page state starts at Home.
- Sidebar running/completed/recent experiments are hard-coded mock data.
- Mock data sources are backend route constants in `routes_dataset.py`, `routes_planner.py`, `routes_experiment.py`, `routes_results.py`, and `routes_settings.py`.
- Agent Plan edits do not affect the run or results because they are local React state only.
- The backend returns `yaml_preview`, but the current Agent Plan page does not display it.
- There is no real DatasetAnalyzer, RuleBasedPlanner, LLM Planner, PlanValidator, PlanCompiler, AutoML engine, model registry, split generation, training, or metrics calculation.
- Run status is deterministic: start returns `running`; the next status call returns `completed`.
- Results are deterministic and independent of uploaded file, selected target, selected features, budget, or plan edits.
- Settings form changes are not persisted and are not used by planner calls.
- Test connection never contacts a provider.
- Save final model is a disabled placeholder.
- Dataset Library and sidebar search are placeholders.
- Time Series is only a placeholder.
- Report, Model Details, Predictions, and detailed Configuration tabs are placeholders.
- Pause, stop, retry, resource monitoring, and error recovery are not implemented.
- Error handling is minimal. Network/API failures display generic request errors in some flows; many invalid workflow states show return prompts rather than robust recovery.
- Existing README files contain outdated port references compared with current code.

## 5. P0 Demo Data

Demo CSV path:

```text
workspace/demo_data/p0_feature_table_demo.csv
```

Fields:

- `subject_id`
- `age`
- `bmi`
- `spo2_mean`
- `ppg_feature`
- `sleep_stage`

The file has 24 rows, 6 subjects, and multiple sleep stage classes (`W`, `N1`, `N2`, `N3`, `REM`).

Important: because P0 does not parse uploaded file content, this demo CSV is for realistic demonstration input only. The UI will still show the backend's fixed mock dataset summary after upload.

Recommended demo flow:

1. Run `python run_autolab.py`.
2. Open `http://127.0.0.1:5176`.
3. Click `Feature Table AutoML`.
4. Upload `workspace/demo_data/p0_feature_table_demo.csv`.
5. Keep Target as `sleep_stage`.
6. Keep Features as all features, or switch to manual and select available mock feature columns.
7. Keep Group as `subject_id`.
8. Choose Metric `auto` or `Macro F1`.
9. Choose Validation `auto` or `Leave-One-Subject-Out`.
10. Choose Budget `Quick`.
11. Click `Generate Plan`.
12. Review the mock Agent Plan.
13. Optionally remove/add a model card, knowing this is UI-only.
14. Click start run.
15. Wait for mock completion.
16. Open Results and check Overview plus Leaderboard.

