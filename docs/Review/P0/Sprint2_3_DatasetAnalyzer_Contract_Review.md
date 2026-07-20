# Sprint2.3 DatasetAnalyzer Contract Review

本审查用于确认 Sprint2.3 `DatasetAnalyzer Backend` 开发前，当前前端 Dataset Understanding 页面与未来真实 DatasetAnalyzer 输出是否兼容。

审查范围：

- `frontend/src/pages/FeatureExperimentPage.tsx`
- `frontend/src/types/p0.ts`
- `frontend/src/api/client.ts`
- `backend/app/schemas/p0.py`
- `backend/app/api/routes_dataset.py`
- `docs/Review/P0/P0_5_Sprint_Plan.md`

本轮不实现 DatasetAnalyzer，不修改业务代码。

## 1. 当前数据流

```text
用户在 Feature Table Setup 上传文件
        ↓
FeatureExperimentPage.handleFileChange(file)
        ↓
frontend/src/api/client.ts
previewDataset(file)
        ↓
POST /api/datasets/preview
multipart/form-data: file
        ↓
backend/app/api/routes_dataset.py
preview_dataset(file)
        ↓
返回 DatasetSummary
        ↓
client.ts 补齐 file_size_bytes，并对旧 mock preview 做兼容 normalize
        ↓
workflowStore.setDataset(summary)
        ↓
FeatureExperimentPage 读取 dataset
        ↓
展示 Dataset Summary / Dataset Preview / Target Candidates / Group Candidates
        ↓
用户继续配置 Target / Features / Subject Group
```

当前后端仍在 `routes_dataset.py` 中直接拼装固定 mock `DatasetSummary`。Sprint2.3 的目标是改为：

```text
UploadFile
  ↓
backend/app/dataset/loader.py
  ↓
backend/app/dataset/analyzer.py
  ↓
DatasetSummary
  ↓
routes_dataset.py response
```

## 2. 当前 DatasetSummary 字段对照表

| 字段名 | Frontend 使用位置 | Backend 定义 | 是否一致 |
| --- | --- | --- | --- |
| `dataset_id` | `ExperimentDraft.dataset_id` 写入 draft；当前 UI 不直接展示 | `DatasetSummary.dataset_id: str` | 一致 |
| `filename` | `buildExperimentName(dataset.filename)`；Dataset Summary 文件名展示；Full Preview header 展示 | `filename: str` | 一致 |
| `file_size_bytes` | `formatBytes(dataset.file_size_bytes)`；`client.ts` 在后端缺失时用浏览器 `file.size` 补齐 | `file_size_bytes: Optional[int] = None` | 基本一致，前端为 optional |
| `format` | 当前前端类型定义存在；当前 Setup UI 基本未依赖 | `format: str` | 一致 |
| `rows` | Dataset Summary 行数展示 | `rows: int` | 一致 |
| `columns` | Dataset Summary 列数展示 | `columns: int` | 一致 |
| `preview` | `RawPreview` 显示前 5 行；`FullDatasetPreviewPage` 显示全部 preview rows；`client.ts` 对旧 2 行 mock 做补齐 | `preview: list[dict[str, Any]]` | 结构一致；语义需在 Sprint2.3 明确为真实数据前 N 行 |
| `column_summaries` | 生成 `columns`；Target 下拉、Features 下拉、Subject/Group 下拉均依赖；当前 UI 不再单独展示 Column Information | `column_summaries: list[ColumnSummary]` | 一致 |
| `target_candidates` | 上传后自动填入 `Target` 第一个候选；候选目标列区域展示 | `target_candidates: list[str]` | 一致 |
| `group_candidates` | 上传后自动填入 `Subject / Group` 第一个候选；疑似 Group 列区域展示 | `group_candidates: list[str]` | 一致 |

`ColumnSummary` 对照：

| 字段名 | Frontend 使用位置 | Backend 定义 | 是否一致 |
| --- | --- | --- | --- |
| `name` | Target / Features / Subject Group 下拉选项；feature filtering | `name: str` | 一致 |
| `dtype` | 当前前端类型存在；Sprint2.3 后可继续用于数据理解/Planner | `dtype: str` | 一致 |
| `missing_ratio` | 当前前端类型存在；当前 UI 不展示 Column Information，但 Planner 后续会依赖 | `missing_ratio: float` | 一致 |
| `unique_count` | 当前前端类型存在；Planner 后续可依赖 | `unique_count: int` | 一致 |
| `role_hint` | 当前类型存在；前端当前不直接依赖 | `role_hint: Optional[str] = None` | 一致 |

## 3. 类型一致性检查

| 字段 | Frontend TypeScript | Backend Pydantic | 一致性 | 备注 |
| --- | --- | --- | --- | --- |
| `dataset_id` | `string` | `str` | 一致 | 真实 Analyzer 仍需生成稳定 id |
| `filename` | `string` | `str` | 一致 | 应保留原始文件名，不要求本地绝对路径 |
| `file_size_bytes` | `number \| undefined` | `Optional[int]` | 一致 | 建议后端真实返回，前端 fallback 可保留 |
| `format` | `string` | `str` | 一致 | 建议固定为 `csv` / `xlsx` / `xls` 等小写值 |
| `rows` | `number` | `int` | 一致 | 应为真实数据行数，不含 header |
| `columns` | `number` | `int` | 一致 | 应为真实列数 |
| `preview` | `Record<string, unknown>[]` | `list[dict[str, Any]]` | 一致 | JSON object array；值允许 string/number/null/bool |
| `column_summaries` | `ColumnSummary[]` | `list[ColumnSummary]` | 一致 | 每个真实列都应有一条 summary |
| `target_candidates` | `string[]` | `list[str]` | 一致 | 必须是真实列名子集 |
| `group_candidates` | `string[]` | `list[str]` | 一致 | 必须是真实列名子集 |
| `ColumnSummary.name` | `string` | `str` | 一致 | 必须等于真实列名 |
| `ColumnSummary.dtype` | `string` | `str` | 一致 | 建议 Sprint2.3 统一 dtype 枚举/命名 |
| `ColumnSummary.missing_ratio` | `number` | `float` | 一致 | 建议范围固定为 `0 <= x <= 1` |
| `ColumnSummary.unique_count` | `number` | `int` | 一致 | 非负整数 |
| `ColumnSummary.role_hint` | `string \| null \| undefined` | `Optional[str]` | 一致 | 建议取值 `target` / `group` / `feature` / null |

Nullable / optional 检查：

- `file_size_bytes`：允许缺失或 null。前端已用 `file.size` fallback，兼容。
- `role_hint`：允许 null/缺失，兼容。
- `preview`：不应为 null；无数据时返回空数组。
- `column_summaries`：不应为 null；至少返回空数组。
- `target_candidates` / `group_candidates`：不应为 null；无候选时返回空数组。

## 4. Sprint2.3 需要修改的接口

### 需要保持不变的字段

以下字段名和类型应保持不变，避免破坏当前 Setup 页面：

- `dataset_id: string`
- `filename: string`
- `file_size_bytes?: number`
- `format: string`
- `rows: number`
- `columns: number`
- `preview: Array<Record<string, unknown>>`
- `column_summaries: ColumnSummary[]`
- `target_candidates: string[]`
- `group_candidates: string[]`

`ColumnSummary` 字段也应保持不变：

- `name: string`
- `dtype: string`
- `missing_ratio: number`
- `unique_count: number`
- `role_hint?: string | null`

### 需要调整的实现

当前需要从 mock 改为真实实现：

- `routes_dataset.py` 不应直接拼固定 `DatasetSummary`。
- 新增 `backend/app/dataset/loader.py`：负责读取 CSV/XLSX。
- 新增 `backend/app/dataset/analyzer.py`：负责生成 rows、columns、preview、column summaries、missing rate、unique count、target candidates、group candidates。
- `routes_dataset.py` 应调用 loader/analyzer，并返回同一个 `DatasetSummary` schema。

### 建议清理 / 后续注意

- `frontend/src/api/client.ts` 当前存在 `normalizePreviewRows()`，用于旧 mock 只返回 2 行时补齐 P0 preview。Sprint2.3 后真实 Analyzer 返回真实 preview，该兼容逻辑可以保留但不应触发；后续可单独清理。
- 前端上传后当前会自动选择 `target_candidates[0]` 和 `group_candidates[0]`。这与最新验收口径一致，但要求 Sprint2.3 的候选生成必须保守，避免错误自动填入。
- 如果真实文件解析失败，建议后端返回明确 4xx 错误和 message，前端当前会显示 generic error message，后续可增强错误结构，但不属于 Sprint2.3 必须项。

## 5. 建议的数据契约

建议 Sprint2.3 后端最终保持以下契约。

### TypeScript

```ts
export type ColumnSummary = {
  name: string;
  dtype: "string" | "category" | "int" | "float" | "bool" | "datetime" | "unknown" | string;
  missing_ratio: number;
  unique_count: number;
  role_hint?: "target" | "group" | "feature" | null;
};

export type DatasetSummary = {
  dataset_id: string;
  filename: string;
  file_size_bytes?: number;
  format: "csv" | "xlsx" | "xls" | string;
  rows: number;
  columns: number;
  preview: Array<Record<string, string | number | boolean | null>>;
  column_summaries: ColumnSummary[];
  target_candidates: string[];
  group_candidates: string[];
};
```

### Python / Pydantic

```py
class ColumnSummary(BaseModel):
    name: str
    dtype: str
    missing_ratio: float
    unique_count: int
    role_hint: Optional[str] = None


class DatasetSummary(BaseModel):
    dataset_id: str
    filename: str
    file_size_bytes: Optional[int] = None
    format: str
    rows: int
    columns: int
    preview: list[dict[str, Any]]
    column_summaries: list[ColumnSummary]
    target_candidates: list[str]
    group_candidates: list[str]
```

### Contract Rules

- `rows` is the number of data rows, excluding header.
- `columns` is the number of columns in the parsed dataset.
- `preview` is the first N rows of parsed data. N can be 5, 10, or backend-defined, but it must be real file data.
- `preview` keys must match original column names.
- `column_summaries.length` should equal `columns`.
- Every `column_summaries[i].name` must exist in the parsed dataset columns.
- `missing_ratio` must be a float from 0 to 1.
- `unique_count` must be a non-negative integer.
- `target_candidates` and `group_candidates` must contain only existing column names.
- `group_candidates` should prioritize names such as `subject_id`, `patient_id`, `user_id`, `group_id`, `participant_id`.
- `target_candidates` should be conservative because the frontend may auto-fill the first candidate into Target.
- No Agent, Planner, LLM, AutoML training, metric recommendation, validation recommendation, or YAML generation should occur in this endpoint.

## 6. Compatibility Verdict

当前前后端字段契约总体兼容 Sprint2.3 的真实 DatasetAnalyzer。

需要重点保证：

- 不改字段名。
- 不把 arrays 返回为 null。
- `preview` 和 `column_summaries` 必须来自同一个真实解析结果。
- `target_candidates` / `group_candidates` 必须是现有列名。
- `routes_dataset.py` 只负责接口编排，不继续承载 analyzer 逻辑。

结论：可以开始 Sprint2.3 DatasetAnalyzer Backend，但应以保持当前 `DatasetSummary` schema 为硬约束。
