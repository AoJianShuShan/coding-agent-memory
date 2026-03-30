---
name: coding-agent-memory
description: 为 Codex / coding agent 提供项目级长期记忆 / 永久记忆 / 赛博记忆工作流，基于 repo 本地 `.agent-memory/` 建立、校验、维护和评估结构化文件记忆。用户提到“长期记忆”“永久记忆”“赛博记忆”“项目记忆”“agent memory”“memory init”“review-queue”“system 常驻”“episode / procedural / semantic / decisions”，或要求为 coding 项目初始化、治理、审查 per-project memory 且避免把历史 transcript 直接塞满上下文时使用；也可显式使用 `$coding-agent-memory`。
---

# Coding Agent Memory

执行目标：为当前项目建立并维护一套可回源、可治理、可版本化的 `.agent-memory/`，同时把高作用域写入收束到 `review-queue` 和人工确认边界里。

## 快速入口

### 初始化项目记忆

在项目根目录执行：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/init_memory.py" \
  --repo-root "<repo-root>"
```

`init_memory.py` 只允许首次执行一次；如果项目已经初始化过，它会硬失败。

默认会一并创建 `evidence/canary-suite.yaml`，这样后续 `new_episode.py` 可以自动补任务级 canary 记录。

初始化后立刻校验：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/validate_memory.py" \
  --repo-root "<repo-root>"
```

如果项目已初始化，且至少还保留一个初始化锁，但只是少了目录、单个锁文件或薄模板，用：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/repair_memory.py" \
  --repo-root "<repo-root>"
```

如果两个初始化锁都丢了，不要直接 repair；应先从 git 恢复锁文件，再继续。

### 任务收尾

先创建一条 episode：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/new_episode.py" \
  --repo-root "<repo-root>" \
  --title "<task-title>" \
  --summary "<result-summary>"
```

说明：

- 如果项目里已经有 `evidence/canary-suite.yaml`，`new_episode.py` 会默认自动追加一条粗粒度 canary 结果。
- 如需临时关闭，可显式追加 `--no-auto-canary`。

如果要把高 scope 变更先入队，而不是直接落盘：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/propose_change.py" \
  --repo-root "<repo-root>" \
  --target "system/project-map.md" \
  --reason "<why-this-should-change>"
```

### 周期维护与基础评估

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/maintain_memory.py" \
  --repo-root "<repo-root>" \
  --write-report

python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/evaluate_memory.py" \
  --repo-root "<repo-root>" \
  --write-report

python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/usage_report.py" \
  --repo-root "<repo-root>" \
  --write-report
```

### 任务级 canary 评测

新项目执行 `init_memory.py` 后，默认已经有一套 canary 场景；旧项目若尚未补齐，可手动初始化一次：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/init_canary_suite.py" \
  --repo-root "<repo-root>"
```

日常情况下，不需要你手动记字段。只要任务收尾时执行 `new_episode.py`，就会在 suite 存在时自动写入一条粗粒度结果。

如果需要手工覆盖或精确补记，再用：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/record_canary_result.py" \
  --repo-root "<repo-root>" \
  --scenario-id "resume-after-compact" \
  --variant "baseline-20260330" \
  --task-outcome success \
  --first-correct yes \
  --recall-miss no \
  --false-recall no
```

要比较两个版本时：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/canary_report.py" \
  --repo-root "<repo-root>" \
  --baseline "baseline-20260330" \
  --candidate "candidate-20260331" \
  --write-report
```

### 每回合显式 `turn-use` mini-resume

如果你希望默认 mini-resume 不再只是约定，而是有可观测记录，优先用：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/turn_use.py" \
  --repo-root "<repo-root>" \
  --trigger-reason "<current-request>"
```

说明：

- 这会输出固定 mini-resume：`system/` 三件套、`scratch/active-handoff.md`、`scratch/current-plan.md`、当前 git 工作树摘要。
- 同时会自动把一次 `turn_use` 事件写进 `evidence/logs/memory-ops-YYYY-MM.jsonl`。
- 如果本轮还额外读取了 repo 内其他路径，可追加 `--read-path "<repo-relative-path>"` 补记。

### 手动 `/compact` 三步

用户侧推荐用法：

- `prep-compact` = 压缩前准备
- `/compact` = 手动压缩
- `after-compact` = 压缩后恢复

压缩前准备：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/prep_compact.py" \
  --repo-root "<repo-root>" \
  --goal "<current-goal>" \
  --next-step "<next-step>"
```

压缩后恢复：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/after_compact.py" \
  --repo-root "<repo-root>"
```

### `soft reminder` 软提醒

如果 agent 能观察到“剩余上下文比例”，按下面三档做非强制提醒：

- 剩余 `30%`
  - 轻提醒：可以考虑先做一次 `prep-compact`
- 剩余 `20%`
  - 强化提醒：建议尽快做一次 `prep-compact`
- 剩余 `15%`
  - 临近压缩提醒：如果当前工作段还没落热状态，优先先做 `prep-compact`

如果 agent 看不到剩余比例，就不要假装知道百分比；只在下面这些场景给一次短提醒：

- 线程明显变长
- 准备多文件大改
- 准备手动 `/compact`

提醒是 `soft reminder`，不是 `hard-stop`。不要因为提醒而强行打断用户当前动作。

### 线程变长、准备 `/compact`、或 compact 后续接

注意：

- `resume_memory.py` 是显式恢复助手，不是唯一恢复路径。
- 默认恢复路径仍然是每回合 `turn-use` 的固定 mini-resume。

先做一次运行热态 checkpoint：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/checkpoint_memory.py" \
  --repo-root "<repo-root>" \
  --mode pre-compact \
  --goal "<current-goal>" \
  --next-step "<next-step>"
```

如果已经 compact、`/clear`、或明显丢了当前工作段状态：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/resume_memory.py" \
  --repo-root "<repo-root>"
```

## 工作流选择

### 1. 初始化阶段

满足任一条件时，先跑 `init_memory.py`：

- 项目还没有 `.agent-memory/`
- 项目根目录还没有初始化锁
- 需要为新项目建立第一版记忆骨架

如果项目已经初始化过，且至少还保留一个初始化锁，但缺少 `system/`、`review-queue/`、单个锁文件或关键薄模板，不要再跑 init，改跑 `repair_memory.py`。如果两个锁都丢了，先从 git 恢复锁文件。

然后读取 [schema-and-layout.md](references/schema-and-layout.md) 和 [workflow.md](references/workflow.md)。

### 1.5 升级与迁移阶段

当 skill 本体已经升级，但项目 `.agent-memory/` 是旧数据时：

1. 先跑 `validate_memory.py`。
2. 如果只是缺骨架，且至少还保留一个初始化锁，跑 `repair_memory.py`。
3. 如果是 schema 或语义契约变化，不要 re-init，也不要把 `repair` 当 migration。
4. 读取 [upgrade-and-migration.md](references/upgrade-and-migration.md) 再决定项目动作。

### 2. 日常使用阶段

当用户要继续 coding 任务、排障、续接旧任务时：

1. 优先运行 `turn_use.py`，把固定 mini-resume 变成可审计事件，而不只是口头约定。
2. 遇到长线程或工作段切换时，把热状态写进 `scratch/active-handoff.md` 与 `scratch/current-plan.md`。
3. compact、`/clear` 或明确需要快速恢复摘要时，再显式运行 `resume_memory.py`。
4. 把 `git status -sb` 视为 mini-resume 的固定现实信号之一。
5. 当前代码、git 工作树、日志、测试结果优先于旧记忆。
6. 热路径只保留 evidence 和 scratch 热状态，不大规模重写长期记忆。
7. 如果能看到剩余上下文比例，在 `30% / 20% / 15%` 三档给 `soft reminder`；看不到比例时退化为长线程启发式提醒。

### 3. 任务收尾阶段

任务结束或一个明确工作单元结束时：

1. 先写 episode。
2. episode 创建后，默认会在 suite 存在时自动补一条粗粒度 canary 结果。
3. 再判断是否升级到 `procedural / semantic / decisions`。
4. 若候选涉及 `system/*.md` 或 `~/.agent-memory/user/*.md`，只允许先写 `review-queue/` 提案。

### 4. 周期维护阶段

在出现重复、冲突、堆积、`system/` 变厚时：

1. 跑 `maintain_memory.py` 生成非破坏性维护报告。
2. 回读 [governance.md](references/governance.md) 判断哪些能自动处理，哪些必须硬停。
3. 如需继续整理，再由 agent 基于报告执行人工可审计改动。

### 5. 评估阶段

当用户要看这套记忆有没有变好时：

1. 先跑 `usage_report.py`，回答“它最近到底有没有在工作”。
2. 再跑 `evaluate_memory.py`，看结构/卫生基线和最近 usage signals（使用信号）。
3. 再用 `canary_report.py` 比较自动收集到的固定任务集结果，必要时混合手工覆盖结果。
4. 最后再结合真实任务结果、回归样例和人工复核补充判断。
5. 不要把当前脚本输出误当成完整任务效果评估。

## 固定边界

- 把 `.agent-memory/` 视为项目主存；项目事实不写进全局层。
- 把 `init` 视为一次性 bootstrap，不允许同一个项目跑第二次。
- 只把 `coding / tool / review / workflow` 四类稳定偏好放进 `~/.agent-memory/user/`。
- 只把 `review-queue/` 当提案缓冲层，不把它当常规 recall 来源。
- 把 `system/*.md` 视为常驻导航层；运行期真正新增、改写、移动都必须人工确认。
- 把 `scratch/active-handoff.md` 视为运行热态入口；允许高频覆盖，不把它升级为长期真相。
- 把 compression 视为派生层，不用它替代原文或证据。
- 把 auto compact 当既成事实；优先用 checkpoint / resume 降低损失，而不是依赖“彻底关闭它”。
- 把每回合固定 mini-resume 视为默认恢复路径，而不是先做“失忆检测”。

## 使用 bundled resources

- 需要看目录骨架、frontmatter、文件创建规则时，读取 [schema-and-layout.md](references/schema-and-layout.md)。
- 需要按节奏执行 `turn-use / close-task / maintain / evaluate` 时，读取 [workflow.md](references/workflow.md)。
- 需要设计或运行任务级前后对比时，读取 [canary-evaluation.md](references/canary-evaluation.md)。
- 需要把默认 mini-resume 变成可观测事件时，优先用 `turn_use.py`，不要只靠人工脑内执行。
- 需要判断自动执行、待审队列、硬停确认边界时，读取 [governance.md](references/governance.md)。
- 需要判断 skill 升级后项目该直接继续用、先 repair、还是单独 migration 时，读取 [upgrade-and-migration.md](references/upgrade-and-migration.md)。
- 需要真正落盘项目骨架、episode、proposal 或报告时，优先用 `scripts/`，不要临时手写一套不同格式。
- 需要在长线程、手动 `/compact`、或 compact 后续接时，优先用 `checkpoint_memory.py` 和 `resume_memory.py`。
- 需要按用户侧 3 命令工作流执行手动 `/compact` 时，优先用 `prep_compact.py` 和 `after_compact.py`。
- 需要判断最近一段时间 skill 有没有真实使用、哪些入口最常被调用时，优先用 `usage_report.py`。
- 需要比较 skill 迭代前后是否真的更好用时，优先看 `new_episode.py` 自动产生的 canary 结果，再用 `canary_report.py` 汇总；只有在自动推断不够准时，才补 `record_canary_result.py`。
- 需要补齐已初始化项目的缺失骨架时，用 `repair_memory.py`，不要重跑 `init_memory.py`。

## 不要做的事

- 不要把历史 transcript 整体当长期记忆主存。
- 不要初始化一堆空正文文件冒充“已有知识”。
- 不要在没有证据链的情况下把临时判断升级为 `semantic / procedural / decisions`。
- 不要把 `review-queue` 或 `scratch` 当长期真相层。
- 不要静默写入 `system/*.md` 或 `~/.agent-memory/user/*.md`。
