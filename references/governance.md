# Governance

## 三档机制

### 1. auto-execute

默认自动执行：

- `scratch/active-handoff.md`
- `scratch/current-plan.md`
- `scratch/working-notes.md`
- `evidence/logs/*`
- `evidence/diffs/*`
- `evidence/canary-suite.yaml`
- `evidence/logs/canary-runs-*`
- `episodes/YYYY/*.md`
- repo 内普通 `procedural / semantic / decisions`
- 周期性轻整理
- 基础评估脚本

前提：

- `source_refs` 完整
- 作用域仍在当前 repo
- 没有明显强冲突
- 不涉及删除 evidence

### 2. review-queue

先入队、不打断当前任务：

- 拟提升到更高 scope，但暂不确定是否值得
- 拟改 `system/` 或 `~/.agent-memory/user/`，但当前只做提案
- 存在轻微冲突，需要补证据后再裁决
- 价值较高但尚未完全确定的候选

建议字段：

- `proposed_target`
- `reason`
- `risk_level`
- `source_refs`
- `created_at`
- `status`

默认处理节奏：

- 一个明确任务结束时
- 一个排障回合结束时
- 或会话收尾时

只做短摘要，不逐条打断。

### 3. hard-stop

必须立即停下来确认：

- 真正写入 `~/.agent-memory/user/*.md`
- 运行期真正新增、改写、移动任何 `system/*.md`
- 删除或覆盖原始 `evidence`
- 新旧证据强冲突，且已影响当前决策
- schema / validation 多次修正仍失败

## auto compact 的治理立场

- 把 auto compact 当既成事实，不把“完全关闭它”当 skill 前提。
- 运行热态应优先落到 `scratch/`，而不是挤进 `system/`。
- 高频 checkpoint 只允许写 `scratch/` 与 `evidence/`，不自动改写长期主存。
- 手动 `/compact` 前应先做一次 `pre-compact` checkpoint。
- compact 后或 `/clear` 后，优先用 `resume_memory.py` 从 `scratch/` 与当前仓库状态重建。
- skill 不以“先检测失忆”作为控制前提，而以“每回合固定 mini-resume”作为默认路径。
- mini-resume 的固定集合至少应覆盖用户最新请求、`system/` 三件套、`scratch/` 双文件与当前 git 工作树摘要。
- 若运行环境能观察到剩余上下文比例，则在 `30% / 20% / 15%` 三档给 `soft reminder`，提醒先做 `prep-compact`。
- 若运行环境看不到比例，则只能退化为长线程启发式提醒，不应伪造精确阈值。
- `soft reminder` 只提醒，不强制中断，不替代手动 `/compact` 的决定权。

## init 的特殊治理规则

- `init_memory.py` 只能在从未初始化过的项目上执行一次。
- 发现 repo-root 锁、memory-root 锁、已有 `.agent-memory/` 内容、或 git 历史里存在初始化锁时，都必须硬失败。
- 已初始化项目缺目录、缺模板、缺锁文件时，改走 `repair_memory.py`。
- 这条规则的目标不是“幂等”，而是“禁止把 re-init 当修复手段”。

## review-queue 的边界

- 把它当“提案缓冲层”，不要当长期真相层。
- 允许 system / 全局层提案先排队，但不能把排队误当成已经批准。
- 待审项可继续累计，但 `close-task` / `maintain` 应再次汇总提醒。

## system/ 的特殊规则

- `init` 自动创建 `system/*.md` 薄模板是允许的。
- 运行期落盘任何 `system/*.md` 都是高风险动作。
- `system/` 一旦被污染，会反复污染后续每轮读取，因此必须保守。
- `active-handoff` 不再属于 `system/`；它是可频繁改写的运行热态，应留在 `scratch/`。

## 评估边界

第一版脚本评估只覆盖：

- 目录完整性
- frontmatter 覆盖率
- `source_refs` 覆盖率
- `review-queue` backlog
- `system/` 是否过厚
- 最近是否存在可观测操作，以及 `turn_use / checkpoint / resume / episode` 的基础 usage signals

不覆盖：

- 真实任务 goldens
- recall miss / false recall 的完整任务级统计
- latency / token 成本的生产级观测

如果要判断“是否真的更好用”，必须结合真实 coding 任务结果。

## canary 评测边界

- `canary-suite.yaml` 只定义评测场景，不参与常规 recall。
- `canary-runs-*.jsonl` 只记录评测结果，不应被升级成长期真相层。
- 日常优先依赖 `new_episode.py` 的自动 canary 记录；手工补记只作为纠偏覆盖。
- `canary-report-*.md` 是阶段性比较快照，不替代真实任务 evidence。
- 如果 canary 覆盖不足，不要根据一两条局部结果就宣布 skill 变好了。
