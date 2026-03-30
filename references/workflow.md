# Workflow

## 总原则

- 围绕“下一步动作”装配上下文，不围绕“历史有多少”装配上下文。
- 热路径先留证据，再谈抽象。
- 默认把大多数新信息先留在 `episodes/`，而不是直接升成长期规则。
- 高 scope 候选先写 `review-queue/`，真正落盘前人工确认。
- 把 auto compact 当既成事实，用 `scratch/` checkpoint / resume 控制运行态损失。
- `turn-use` 本身就是每回合固定 mini-resume，不依赖“先检测失忆”。

## 1. init

适用场景：

- 新项目首次接入 `.agent-memory/`
- 项目根目录与 `.agent-memory/` 下都不存在初始化锁

执行步骤：

1. 运行 `scripts/init_memory.py --repo-root "<repo-root>"`。
2. 运行 `scripts/validate_memory.py --repo-root "<repo-root>"`。
3. 默认一并生成 `evidence/canary-suite.yaml`，为后续自动评测准备骨架。
4. 只把初始化结果当骨架，不把它当“已经完成的项目知识”。

关键约束：

- `init` 是一次性 bootstrap，不是补骨架工具。
- 已初始化项目若缺文件或缺目录，且至少还保留一个初始化锁，必须改用 `scripts/repair_memory.py`。
- 第二次执行 `init` 应直接失败，而不是“跳过继续”。

初始化后应存在：

- `<repo>/.agent-memory-init.lock`
- `<repo>/.agent-memory/.init-lock.yaml`
- `system/`
- `scratch/`
- `episodes/<YYYY>/`
- `evidence/logs/`
- `evidence/diffs/`
- `semantic/`
- `procedural/`
- `decisions/`
- `review-queue/`

## 2. turn-use

这里的 `turn-use` 就是默认 mini-resume。

为了让它不再只是文档约定，推荐直接跑：

```bash
python3 "$CODEX_HOME/skills/coding-agent-memory/scripts/turn_use.py" \
  --repo-root "<repo-root>" \
  --trigger-reason "<current-request>"
```

这一步会：

- 输出固定 mini-resume
- 把 `turn_use` 事件写进 `evidence/logs/memory-ops-YYYY-MM.jsonl`
- 让后续 `usage_report.py` 能回答“最近到底有没有在工作”

每轮执行顺序：

1. 识别当前任务信号：
   - 用户最新请求
   - 当前计划
   - 当前活动文件
   - 当前错误 / 日志 / 测试状态
   - 当前 git 工作树状态（如 `git status -sb`）
2. 读取项目常驻薄基座：
   - `system/memory-policy.md`
   - `system/project-map.md`
   - `system/command-map.md`
3. 读取运行热态：
   - `scratch/active-handoff.md`
   - `scratch/current-plan.md`
4. 按需再读：
   - 当前模块相关 `semantic/`
   - 当前操作链相关 `procedural/`
   - 当前改动涉及的 `decisions/`
   - 必要时补相似 `episodes/`
5. 如记忆冲突或过时，立刻回当前代码、日志、配置、测试结果核查。

关键理解：

- 不需要先判断“刚才是否 compact”
- 也不需要先判断“模型是否已经失忆”
- 应先看当前仓库现实，再决定是否补读更多旧记忆
- 只要开始新一回合，就先跑这套固定小恢复

热路径禁止事项：

- 不默认加载全部长期记忆。
- 不把 `review-queue/` 读进常规上下文。
- 不在做事过程中大规模改写长期记忆。

可观测性约束：

- 如果本轮只在脑内“按规则读了这些文件”，但没有显式 `turn_use` 事件，就无法回答它最近是否真的在工作。
- 因此，推荐把 `turn_use.py` 当作默认入口，而不是仅把它留在说明文档里。

## 3. checkpoint

适用场景：

- 进入长链重构、多文件修改、长时间排障前
- 关键测试 / 关键日志 / 关键 diff 刚出现后
- 用户刚改变方向或新增硬约束后
- 准备手动 `/compact` 前
- 准备中途汇报，但任务还没真正 close 时

执行步骤：

1. 运行 `scripts/checkpoint_memory.py --repo-root "<repo-root>" ...`。
2. 把当前目标、已完成、下一步、blocker、evidence 引用写入 `scratch/active-handoff.md`。
3. 如计划已变化，同步刷新 `scratch/current-plan.md`。
4. 如有临时判断，可追加到 `scratch/working-notes.md`。

边界：

- checkpoint 只写运行热态，不直接改 `system/`。
- checkpoint 不是 episode，也不是长期升级。
- `pre-compact` checkpoint 优先级高于“先压缩再说”。
- checkpoint 的目标是缩小未落盘损失窗口，不是检测 compact 事件。

### 用户侧手动 `/compact` 推荐入口

如果用户要执行固定 3 步：

1. `prep-compact`
   - 对应 `scripts/prep_compact.py`
2. `/compact`
3. `after-compact`
   - 对应 `scripts/after_compact.py`

### soft reminder 阈值

如果当前运行环境能观察到“剩余上下文比例”，按下面三档提醒：

- 剩余 `30%`
  - 发一次轻提醒：可以考虑先做 `prep-compact`
- 剩余 `20%`
  - 发一次强化提醒：建议尽快做 `prep-compact`
- 剩余 `15%`
  - 发一次临近压缩提醒：若当前工作段还没落热状态，优先先做 `prep-compact`

边界：

- 这是 `soft reminder`，不是 `hard-stop`
- 每档最多提醒一次，避免噪音
- 如果看不到剩余比例，就不要编造百分比
- 看不到比例时，只在长线程、多文件大改、准备手动 `/compact` 前做启发式提醒

## 4. resume

适用场景：

- 手动 `/compact` 之后
- `/clear` 或明显线程漂移之后
- 用户要求续接旧任务
- 需要快速输出当前工作段摘要时

执行步骤：

1. 运行 `scripts/resume_memory.py --repo-root "<repo-root>"`。
2. 先看 `scratch/active-handoff.md` 与 `scratch/current-plan.md`。
3. 再看 `git status -sb` 与 `git diff --stat`。
4. 最后打开 handoff 里引用的 `evidence/*`。

边界：

- resume 是显式恢复助手，不是唯一恢复路径。
- 默认恢复路径仍然是每回合 `turn-use` 的 mini-resume。
- resume 是重建当前工作段，不是加载全部长期记忆。
- 如果 `scratch/` 与实时仓库状态冲突，以实时仓库为准。

## 5. close-task

在一个明确任务、排障回合、或工作单元结束时执行：

1. 用 `scripts/new_episode.py` 创建一条 episode。
2. 如果项目里已有 `evidence/canary-suite.yaml`，`new_episode.py` 默认自动追加一条粗粒度 canary 结果。
3. 判断是否满足升级条件：
   - 已验证
   - 未来大概率复用
   - 范围清晰
   - 有 `source_refs`
4. 满足条件时：
   - 稳定方法 -> `procedural/`
   - 稳定事实 -> `semantic/`
   - 关键取舍 -> `decisions/`
5. 若候选涉及 `system/*.md` 或 `~/.agent-memory/user/*.md`：
   - 用 `scripts/propose_change.py` 入 `review-queue/`
   - 只做提案，不直接落盘

## 6. maintain

适用场景：

- 重复条目增多
- stale / conflict 增多
- `system/` 变厚
- `review-queue/` 堆积

执行步骤：

1. 运行 `scripts/maintain_memory.py --repo-root "<repo-root>" --write-report`。
2. 读取维护报告，确认：
   - 哪些只是卫生问题
   - 哪些涉及高 scope
   - 哪些需要更多证据
3. 只执行可审计、可回退的整理动作。

维护阶段也不要做的事：

- 不删除原始 `evidence`
- 不拿压缩摘要替代原文
- 不把后台整理变成黑盒自动重写

## 7. repair

适用场景：

- 已初始化项目缺少目录
- 至少还保留一个初始化锁，但另一个锁被误删
- 薄模板被误删

执行步骤：

1. 确认项目曾经初始化过，且 repo-root 锁或 memory-root 锁至少还存在一个。
2. 运行 `scripts/repair_memory.py --repo-root "<repo-root>"`。
3. 重新运行 `scripts/validate_memory.py --repo-root "<repo-root>"`。
4. 如果两个锁都丢了，先从 git 恢复锁文件，不要直接 repair。

边界：

- `repair` 只补缺失内容，不覆盖已有内容。
- `repair` 不是 re-init。

## 8. evaluate

第一版评估分两层：

1. 脚本层：
   - 用 `scripts/usage_report.py` 看最近是否存在可观测操作
   - 用 `scripts/evaluate_memory.py` 看结构、frontmatter、source refs、queue backlog、system thinness 与最近 usage signals
2. 任务层：
   - 新项目默认已有 `canary-suite.yaml`；旧项目缺失时可用 `scripts/init_canary_suite.py` 补齐
   - 默认依赖 `scripts/new_episode.py` 自动记录粗粒度结果
   - 自动推断不够准时，再用 `scripts/record_canary_result.py` 手工覆盖
   - 用 `scripts/canary_report.py` 比较 baseline / candidate
   - 看是否更快定位模块
   - 看是否减少无效试错
   - 看是否减少重复犯错

注意：

- 当前脚本只覆盖“使用可见性 + 结构/卫生基线”，不替代真实任务 goldens。
- 如果脚本评估通过，但真实任务表现退化，优先相信真实任务。

## 9. upgrade-and-migration

skill 升级后，项目动作按下面顺序判断：

1. 先跑 `scripts/validate_memory.py`
2. 若只是缺骨架，且至少还保留一个初始化锁，跑 `scripts/repair_memory.py`
3. 若涉及 schema / 语义契约变化，单独做 migration，不要 re-init

详细规则见：

- `references/upgrade-and-migration.md`
