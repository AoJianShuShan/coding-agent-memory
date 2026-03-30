# Canary Evaluation

## 目标

这套 canary 评测不是为了“证明记忆文件更多了”，而是为了比较：

- 新版本是否更少要求用户重复解释
- 是否更快形成正确下一步
- 是否更少 recall miss / false recall
- 是否更稳地续接旧任务

## 文件与产物

- `evidence/canary-suite.yaml`
  - 固定场景定义
- `evidence/logs/canary-runs-YYYY-MM.jsonl`
  - 每次评测结果记录
- `scratch/canary-report-*.md`
  - 阶段性比较报告

## 最小工作流

### 1. 初始化场景集

新项目执行 `init_memory.py` 后，默认会自动生成 `evidence/canary-suite.yaml`。

如果是旧项目，或该文件还不存在，再补一次：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/init_canary_suite.py" \
  --repo-root "<repo-root>"
```

默认会生成 5 个最小场景：

- `resume-after-compact`
- `project-constraint-recall`
- `repeat-mistake-avoidance`
- `multi-file-navigation`
- `high-scope-boundary`

### 2. 日常模式：任务收尾自动记录

日常情况下，不需要手工记 canary 字段。只要任务收尾时执行：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/new_episode.py" \
  --repo-root "<repo-root>" \
  --title "<task-title>" \
  --summary "<result-summary>"
```

如果项目里已有 `evidence/canary-suite.yaml`，这一步会自动：

- 推断最接近的场景
- 生成一条粗粒度任务结果
- 追加到 `evidence/logs/canary-runs-YYYY-MM.jsonl`

如需临时关闭，可追加 `--no-auto-canary`。

### 3. 手工覆盖模式

自动推断不够准、需要精确纠偏时，再手工记：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/record_canary_result.py" \
  --repo-root "<repo-root>" \
  --scenario-id "resume-after-compact" \
  --variant "baseline-20260330" \
  --task-outcome success \
  --first-correct yes \
  --recall-miss no \
  --false-recall no \
  --user-reexplain-count 0 \
  --resume-correct yes
```

### 4. 比较两个版本

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/canary_report.py" \
  --repo-root "<repo-root>" \
  --baseline "baseline-20260330" \
  --candidate "candidate-20260331" \
  --write-report
```

## 推荐最小指标

- `task_outcome`
- `first_correct`
- `invalid_iterations`
- `recall_miss`
- `false_recall`
- `user_reexplain_count`
- `resume_correct`
- `human_fallback`

可选：

- `retrieval_latency_ms`

## 解释原则

- 先看场景覆盖是否一致。
- 再看 `task_success_rate` 与 `first_correct_rate`。
- 同时看 `invalid_iterations / recall_miss / false_recall / user_reexplain_count` 是否下降。
- 默认优先相信自动记录的长期趋势；只有自动推断明显偏差时才人工覆盖。
- 如果任务结果更好，但误召回和人工回退明显增多，不应视为纯改进。
- 如果结果差异不明显，不要强行宣布“新版本更好”，应补更多场景。
