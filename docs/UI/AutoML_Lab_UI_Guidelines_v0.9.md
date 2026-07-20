# AutoML Lab UI Guidelines v0.9

## 产品定位

AutoML Lab 是面向算法工程师的 AI Agent 驱动 AutoML 算法验证平台，用于快速完成数据理解、实验方案生成、模型训练、结果对比和可复现实验交付。

## UI 关键词

- 专业
- 简洁
- 可信
- 可解释
- 高效

## 整体风格

- 浅色主题。
- ChatGPT 式左侧 Sidebar。
- MLJAR / AutoLab 风格实验工作台。
- 大面积留白，避免后台管理系统的拥挤感。
- 卡片式布局，圆角、柔和阴影、轻量 hover 反馈。
- 页面结构强调实验流程和 Agent 决策解释。

## 颜色规范

| Token | Color |
| --- | --- |
| Primary | `#1595D3` |
| Success | `#10B981` |
| Warning | `#F59E0B` |
| Error | `#EF4444` |
| Background | `#F6F8FC` |
| Card | `#FFFFFF` |
| Border | `#E5E7EB` |

## Layout

- Sidebar 宽度：`220px`。
- 主内容最大宽度：`1200px ~ 1280px`。
- 页面边距：`40px`。
- 卡片间距：`24px`。
- Header 固定在 Sidebar 顶部。
- Footer 固定在 Sidebar 底部。
- 实验列表区域独立滚动。

## Sidebar 结构

1. AutoML Lab
2. `+ 开启新实验`
3. 搜索实验
4. Dataset Library
5. 运行中实验
6. 已完成实验
7. 最近实验
8. Settings
9. P0 Mock Mode

## 页面流程

```text
Home -> Setup -> Agent Plan -> Run -> Results
```

## Home 规范

首页标题固定为：

```text
Start a new experiment
AI 自动验证平台
```

首页仅保留两张入口卡片：

- Feature Table AutoML
- Time Series AutoML

Home 背景使用柔和 Aurora 风格，透明度低，不抢占主体内容。

## Setup 页面模板

Setup 页面用于配置实验输入，结构为：

1. Dataset
2. Problem Setup
3. Experiment Strategy
4. Advanced Options

## Agent Plan 页面模板

Agent Plan 是产品核心页面，用于解释和确认 Agent 生成的实验方案，结构为：

1. Dataset Analysis
2. Task Understanding
3. Metric Recommendation
4. Validation Strategy
5. Model Selection
6. Optimization Strategy
7. Planner Details

## Run 页面模板

Run 页面展示当前实验执行状态，核心信息包括：

- 当前阶段
- 当前模型
- 当前 Trial
- 当前 Fold
- 日志

## Results 页面模板

Results 页面采用 Tab 信息架构：

- Overview
- Leaderboard
- Model Details
- Predictions
- Configuration
- Report

## 禁止事项

- 不要后台管理系统风格。
- 不要深色侧栏。
- 不要密集表格。
- 不要全屏长表单。
- UI 修改不得破坏 P0 mock 流程。
- UI 修改不得修改 backend / API / 数据结构。
