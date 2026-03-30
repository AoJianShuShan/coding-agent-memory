# Schema And Layout

## 目录骨架

```text
<repo>/
  .agent-memory-init.lock

<repo>/.agent-memory/
  .init-lock.yaml

  system/
    memory-policy.md
    project-map.md
    command-map.md

  scratch/
    active-handoff.md
    current-plan.md
    working-notes.md

  episodes/
    <YYYY>/
      .gitkeep

  evidence/
    logs/
      .gitkeep
    diffs/
      .gitkeep
    links.md

  semantic/
    .gitkeep

  procedural/
    .gitkeep

  decisions/
    .gitkeep

  review-queue/
    .gitkeep
```

## 为什么这样分层

- `.agent-memory-init.lock`：repo-root 级初始化锁，阻止第二次 init。
- `.agent-memory/.init-lock.yaml`：memory-root 级初始化锁，阻止误把 `.agent-memory/` 当成未初始化目录。
- `system/`：薄常驻导航层，只放稳定入口，不放高频热状态。
- `semantic/`：稳定事实。
- `procedural/`：稳定流程。
- `decisions/`：关键取舍与理由。
- `episodes/`：任务经历与教训。
- `evidence/`：日志、diff、链接等原始证据。
- `evidence/logs/memory-ops-YYYY-MM.jsonl`：skill 使用审计事件，不参与长期 recall，只服务可观测性与评估。
- `evidence/canary-suite.yaml`：固定任务级 canary 场景定义，默认在 init / repair 时补齐。
- `evidence/logs/canary-runs-YYYY-MM.jsonl`：每次 canary 结果记录，可来自自动记录或手工覆盖。
- `scratch/`：运行热态层，承接 checkpoint / resume，不当长期真相层。
- `review-queue/`：提案缓冲层，不当 recall 来源。

## 最小 frontmatter

长期记忆正文文件至少保留：

```yaml
---
type: semantic
description: auth 模块边界与 token refresh 约束
scope: module:src/auth/**
status: verified
updated_at: 2026-03-19
source_refs:
  - evidence/diffs/2026-03-19-auth-refresh-fix.md
---
```

最小字段说明：

- `type`：`system / procedural / semantic / episodic / decision`
- `description`：一句短描述，支撑 progressive disclosure
- `scope`：避免在错误范围里误用正确知识
- `status`：区分 `candidate / observed / verified / canonical / stale`
- `updated_at`：支撑后续 temporal decay 判断
- `source_refs`：回指原始证据或相关 ADR

## 文件创建触发

### 硬触发

- `scratch/active-handoff.md`
  - init 时必须创建；运行中每次 checkpoint 可频繁重写
- `scratch/current-plan.md`
  - init 时必须创建；计划明确或变化时重写
- `evidence/logs/*`
  - 关键错误、关键日志出现时立即创建
  - `turn_use / checkpoint / resume / evaluate / maintain` 等脚本的审计事件也落这里
- `evidence/canary-suite.yaml`
  - 新项目 init 时默认创建
  - 已初始化旧项目可用 `repair_memory.py` 或 `init_canary_suite.py` 补齐
  - 用来固定任务级评测场景，不当 recall 内容
- `evidence/logs/canary-runs-*.jsonl`
  - 执行 `new_episode.py` 且 suite 存在时，会默认自动创建
  - 显式执行 `record_canary_result.py` 时也会创建
  - 用来记录前后版本任务结果，不当长期真相层
- `evidence/diffs/*`
  - 关键 diff / patch 需要保留时立即创建
- `episodes/YYYY/*.md`
  - 任务收尾、排障回合结束时创建

### 软触发

- `procedural/*.md`
  - 同一命令链 / 排障链 / 验证链反复复用
- `semantic/*.md`
  - 模块边界、约束、依赖关系反复被证实
- `decisions/ADR-*.md`
  - 真实取舍会持续影响后续开发

### 人工确认触发

- `system/*.md`
  - 运行期真正新增、改写、移动前必须确认
- `~/.agent-memory/user/*.md`
  - 确认这是跨项目稳定偏好后才能落盘

### 运行热态层约束

- `scratch/active-handoff.md`
  - 允许自动频繁改写
  - 只保存当前目标、已完成、下一步、blocker、evidence 引用
  - 不升级为长期真相，不替代 `episodes/`
- `scratch/current-plan.md`
  - 只保存当前工作段计划
  - 计划变化时可直接覆盖
- `scratch/working-notes.md`
  - 允许追加临时记录
  - 会话后可丢弃，不当长期依据
- `scratch/usage-report-*.md`
  - 只有显式执行 `usage_report.py --write-report` 时才创建
  - 只做阶段性评估快照，不当长期真相层
- `scratch/canary-report-*.md`
  - 只有显式执行 `canary_report.py --write-report` 时才创建
  - 只做阶段性任务级评测快照，不当长期真相层

## 二次初始化防线

要点：

- 首次 init 同时创建 repo-root 锁和 memory-root 锁。
- 只要任意一个锁存在，`init_memory.py` 就必须失败。
- 如果锁丢了，但 git 历史表明该项目曾经初始化过，`init_memory.py` 也必须失败。
- 已初始化项目缺失骨架时，只允许走 `repair_memory.py`。

推荐做法：

- 把两个锁文件纳入项目 git。
- 不要把“补目录”做成重新执行 init。
- 发现 legacy `system/active-handoff.md` 时，不要继续当热状态入口，应迁到 `scratch/active-handoff.md`。

## 全局层约束

允许的全局偏好文件：

- `coding-preferences.md`
- `tool-preferences.md`
- `review-preferences.md`
- `workflow-preferences.md`

禁止内容：

- 项目事实
- 项目模块边界
- 仓库命令链
- 单次任务 episode

## review-queue 契约

建议 frontmatter：

```yaml
---
proposed_target: system/project-map.md
reason: 该导航信息已在多个任务中重复复用
risk_level: high
created_at: 2026-03-19T10:30:00+08:00
status: proposed
source_refs:
  - episodes/2026/task-auth-hardening.md
---
```

用途：

- 先排队，不直接落盘
- 只在 `close-task` / `maintain` 汇总处理
- 不参与常规 recall
