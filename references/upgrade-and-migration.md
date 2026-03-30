# Upgrade And Migration

## 总原则

- `skill` 的升级，不等于项目 `.agent-memory/` 需要重新初始化。
- `init` 只能做一次，永远不要拿 `re-init` 当升级手段。
- 升级后先 `validate`，再判断是否需要 `repair` 或单独 `migration`。

## 两层要分清

### 1. skill 层

位置：

- `~/.codex/skills/coding-agent-memory/`

作用：

- 脚本
- 工作流说明
- references

这层更新后，所有项目默认都会使用新版 skill。

### 2. project memory 层

位置：

- `<repo>/.agent-memory/`

作用：

- 项目自己的长期记忆数据
- 初始化锁
- system / scratch / episodes / evidence / semantic / procedural / decisions

这层是项目数据，不是 skill 副本。

## 升级判断矩阵

### A. 只改 skill 文案或触发词

例如：

- `SKILL.md`
- `agents/openai.yaml`
- references 说明文字

项目动作：

1. 不需要 re-init
2. 通常也不需要 repair
3. 直接继续使用新版 skill

### B. 新增脚本能力，但不改现有 memory 契约

例如：

- 新增只读报告脚本
- 新增 `prep_compact.py`
- 新增 `after_compact.py`

项目动作：

1. 不需要 re-init
2. 通常不需要 repair
3. 直接调用新脚本即可

### C. 修改 memory 骨架，但只是补目录 / 补模板 / 补锁文件

例如：

- 新增必需目录
- 新增必需薄模板
- 新增默认 `canary-suite.yaml`
- 项目里缺少单个初始化锁

项目动作：

1. 先跑 `validate_memory.py`
2. 如果确认只是缺失骨架，跑 `repair_memory.py`
3. 不允许 re-init

前提：

- repo-root 锁或 memory-root 锁至少还存在一个

### D. 修改 schema 或文件语义契约

例如：

- frontmatter 新增必需字段
- 旧文件废弃并迁到新位置
- 某类文件正文格式发生迁移

项目动作：

1. 先跑 `validate_memory.py`
2. 不要指望 `repair_memory.py` 处理语义迁移
3. 应单独提供 `migration` 脚本，或做人工可审计迁移
4. 仍然不允许 re-init

## 推荐升级流程

每次 skill 升级后，建议按下面顺序处理项目：

1. 更新 skill 本体
2. 运行 `scripts/validate_memory.py --repo-root "<repo-root>"`
3. 若只是缺骨架，运行 `scripts/repair_memory.py --repo-root "<repo-root>"`
4. 若涉及 schema / 语义迁移，单独执行 migration
5. 继续正常使用

## 明确禁止

- 不要为了吃到新版 skill 去重跑 `init_memory.py`
- 不要把 `repair` 当 migration
- 不要在锁全丢的情况下直接 repair

## 锁文件丢失时怎么处理

如果两个初始化锁都丢了：

- 先从 git 恢复
- 再跑 `validate`

不要直接：

- `repair`
- 更不要 `re-init`
