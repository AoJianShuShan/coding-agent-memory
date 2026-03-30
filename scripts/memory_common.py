#!/usr/bin/env python3

from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterable

import yaml


MEMORY_ROOT_NAME = ".agent-memory"
ROOT_INIT_LOCK_NAME = ".agent-memory-init.lock"
MEMORY_INIT_LOCK_NAME = ".init-lock.yaml"
SYSTEM_FILES = (
    "system/memory-policy.md",
    "system/project-map.md",
    "system/command-map.md",
)
SCRATCH_FILES = (
    "scratch/active-handoff.md",
    "scratch/current-plan.md",
    "scratch/working-notes.md",
)
LEGACY_SYSTEM_FILES = ("system/active-handoff.md",)
EVIDENCE_FILES = ("evidence/links.md",)
REQUIRED_DIRS = (
    "system",
    "scratch",
    "semantic",
    "procedural",
    "decisions",
    "review-queue",
    "evidence/logs",
    "evidence/diffs",
)
LONG_TERM_DIRS = ("system", "semantic", "procedural", "decisions", "episodes")
GLOBAL_PREF_FILES = (
    "coding-preferences.md",
    "tool-preferences.md",
    "review-preferences.md",
    "workflow-preferences.md",
)
FRONTMATTER_REQUIRED_KEYS = (
    "type",
    "description",
    "scope",
    "status",
    "updated_at",
    "source_refs",
)
AUDIT_LOG_PREFIX = "memory-ops-"
CANARY_RUNS_PREFIX = "canary-runs-"
CANARY_SUITE_RELATIVE_PATH = "evidence/canary-suite.yaml"


def now_local() -> datetime:
    return datetime.now().astimezone()


def today_str() -> str:
    return now_local().date().isoformat()


def timestamp_slug() -> str:
    return now_local().strftime("%Y%m%d-%H%M%S")


def iso_timestamp() -> str:
    return now_local().isoformat(timespec="seconds")


def current_year() -> int:
    return now_local().year


def slugify(value: str) -> str:
    text = value.strip().lower()
    text = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-")
    return text or "entry"


def repo_memory_root(repo_root: str | Path) -> Path:
    return Path(repo_root).expanduser().resolve() / MEMORY_ROOT_NAME


def repo_root_path(repo_root: str | Path) -> Path:
    return Path(repo_root).expanduser().resolve()


def global_user_root(root: str | Path | None = None) -> Path:
    if root is None:
        return Path.home() / ".agent-memory" / "user"
    return Path(root).expanduser().resolve()


def root_init_lock_path(repo_root: str | Path) -> Path:
    return repo_root_path(repo_root) / ROOT_INIT_LOCK_NAME


def memory_init_lock_path(memory_root: str | Path) -> Path:
    return Path(memory_root).expanduser().resolve() / MEMORY_INIT_LOCK_NAME


def write_if_missing(path: Path, content: str) -> bool:
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True


def overwrite(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def ensure_gitkeep(directory: Path) -> bool:
    directory.mkdir(parents=True, exist_ok=True)
    gitkeep = directory / ".gitkeep"
    if gitkeep.exists():
        return False
    gitkeep.write_text("", encoding="utf-8")
    return True


def memory_root_has_content(memory_root: Path) -> bool:
    return memory_root.exists() and any(memory_root.iterdir())


def yaml_list(items: Iterable[str]) -> str:
    values = list(items)
    if not values:
        return " []"
    lines = [""] + [f"  - {item}" for item in values]
    return "\n".join(lines)


def memory_frontmatter(
    *,
    memory_type: str,
    description: str,
    scope: str,
    status: str,
    source_refs: Iterable[str] | None = None,
) -> str:
    refs = list(source_refs or [])
    return "\n".join(
        [
            "---",
            f"type: {memory_type}",
            f"description: {description}",
            f"scope: {scope}",
            f"status: {status}",
            f"updated_at: {today_str()}",
            f"source_refs:{yaml_list(refs)}",
            "---",
            "",
        ]
    )


def init_lock_content(*, repo_root: Path, memory_root: Path, layer: str) -> str:
    return "\n".join(
        [
            f"kind: agent-memory-init-lock/{layer}",
            f"initialized_at: {iso_timestamp()}",
            f"repo_root: {repo_root.as_posix()}",
            f"memory_root: {memory_root.as_posix()}",
            "note: do-not-run-init-twice-use-repair-memory-py-for-missing-files",
            "",
        ]
    )


def review_frontmatter(
    *,
    proposed_target: str,
    reason: str,
    risk_level: str,
    source_refs: Iterable[str] | None = None,
    status: str = "proposed",
) -> str:
    refs = list(source_refs or [])
    return "\n".join(
        [
            "---",
            f"proposed_target: {proposed_target}",
            f"reason: {reason}",
            f"risk_level: {risk_level}",
            f"created_at: {iso_timestamp()}",
            f"status: {status}",
            f"source_refs:{yaml_list(refs)}",
            "---",
            "",
        ]
    )


def load_frontmatter(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.DOTALL)
    if not match:
        return {}, text
    raw_frontmatter, body = match.groups()
    data = yaml.safe_load(raw_frontmatter) or {}
    if not isinstance(data, dict):
        return {}, body
    return data, body


def repo_has_git_history_for_path(repo_root: str | Path, relative_path: str) -> bool:
    repo_root = repo_root_path(repo_root)
    if not (repo_root / ".git").exists():
        return False
    result = subprocess.run(
        ["git", "-C", str(repo_root), "rev-list", "-n", "1", "HEAD", "--", relative_path],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0 and bool(result.stdout.strip())


def iter_markdown_files(root: Path, relative_dir: str) -> Iterable[Path]:
    target = root / relative_dir
    if not target.exists():
        return []
    return sorted(path for path in target.rglob("*.md") if path.is_file())


def relative_to_memory(path: Path, memory_root: Path) -> str:
    return path.relative_to(memory_root).as_posix()


def normalize_logged_path(repo_root: str | Path, raw_path: str | Path) -> str:
    text = str(raw_path).strip()
    if not text:
        return ""
    repo_root_value = repo_root_path(repo_root)
    candidate = Path(text).expanduser()
    try:
        if candidate.is_absolute():
            resolved = candidate.resolve()
        else:
            repo_candidate = repo_root_value / candidate
            memory_candidate = repo_memory_root(repo_root_value) / candidate
            if repo_candidate.exists():
                resolved = repo_candidate.resolve()
            elif memory_candidate.exists():
                resolved = memory_candidate.resolve()
            elif candidate.parts and candidate.parts[0] in {
                "system",
                "scratch",
                "semantic",
                "procedural",
                "decisions",
                "review-queue",
                "episodes",
                "evidence",
            }:
                resolved = memory_candidate.resolve()
            else:
                resolved = repo_candidate.resolve()
        try:
            return resolved.relative_to(repo_root_value).as_posix()
        except ValueError:
            return resolved.as_posix()
    except OSError:
        return text.replace("\\", "/")


def normalize_logged_paths(repo_root: str | Path, raw_paths: Iterable[str | Path] | None) -> list[str]:
    if raw_paths is None:
        return []
    normalized: list[str] = []
    seen: set[str] = set()
    for raw_path in raw_paths:
        value = normalize_logged_path(repo_root, raw_path)
        if value and value not in seen:
            normalized.append(value)
            seen.add(value)
    return normalized


def audit_log_path(repo_root: str | Path) -> Path:
    memory_root = repo_memory_root(repo_root)
    return memory_root / "evidence" / "logs" / f"{AUDIT_LOG_PREFIX}{now_local().strftime('%Y-%m')}.jsonl"


def canary_suite_path(repo_root: str | Path) -> Path:
    return repo_memory_root(repo_root) / CANARY_SUITE_RELATIVE_PATH


def canary_runs_log_path(repo_root: str | Path) -> Path:
    memory_root = repo_memory_root(repo_root)
    return memory_root / "evidence" / "logs" / f"{CANARY_RUNS_PREFIX}{now_local().strftime('%Y-%m')}.jsonl"


def sanitize_audit_metadata(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, item in value.items():
            sanitized = sanitize_audit_metadata(item)
            if sanitized is not None:
                result[str(key)] = sanitized
        return result
    if isinstance(value, (list, tuple, set)):
        result_list = []
        for item in value:
            sanitized = sanitize_audit_metadata(item)
            if sanitized is not None:
                result_list.append(sanitized)
        return result_list
    return str(value)


def append_operation_audit(
    repo_root: str | Path,
    *,
    event_type: str,
    result: str,
    trigger_reason: str | None = None,
    read_paths: Iterable[str | Path] | None = None,
    write_paths: Iterable[str | Path] | None = None,
    metadata: dict[str, Any] | None = None,
) -> Path | None:
    memory_root = repo_memory_root(repo_root)
    if not memory_root.exists():
        return None

    log_path = audit_log_path(repo_root)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    event = {
        "timestamp": iso_timestamp(),
        "thread_id": os.environ.get("CODEX_THREAD_ID", ""),
        "wt_session": os.environ.get("WT_SESSION", ""),
        "repo_root": repo_root_path(repo_root).as_posix(),
        "event_type": event_type,
        "result": result,
        "trigger_reason": (trigger_reason or "").strip(),
        "read_paths": normalize_logged_paths(repo_root, read_paths),
        "write_paths": normalize_logged_paths(repo_root, write_paths),
        "metadata": sanitize_audit_metadata(metadata) or {},
    }

    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    return log_path


def iter_operation_log_paths(repo_root: str | Path) -> list[Path]:
    logs_root = repo_memory_root(repo_root) / "evidence" / "logs"
    if not logs_root.exists():
        return []
    return sorted(logs_root.glob(f"{AUDIT_LOG_PREFIX}*.jsonl"))


def iter_canary_log_paths(repo_root: str | Path) -> list[Path]:
    logs_root = repo_memory_root(repo_root) / "evidence" / "logs"
    if not logs_root.exists():
        return []
    return sorted(logs_root.glob(f"{CANARY_RUNS_PREFIX}*.jsonl"))


def _load_jsonl_records(paths: Iterable[Path], *, days: int | None = None) -> list[dict[str, Any]]:
    cutoff = None if days is None else now_local() - timedelta(days=days)
    events: list[dict[str, Any]] = []
    for path in paths:
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(payload, dict):
                continue
            if cutoff is not None:
                timestamp_raw = payload.get("timestamp")
                if not isinstance(timestamp_raw, str):
                    continue
                try:
                    timestamp = datetime.fromisoformat(timestamp_raw)
                except ValueError:
                    continue
                if timestamp.tzinfo is None:
                    timestamp = timestamp.replace(tzinfo=now_local().tzinfo)
                if timestamp < cutoff:
                    continue
            events.append(payload)
    return events


def load_operation_events(repo_root: str | Path, *, days: int | None = None) -> list[dict[str, Any]]:
    return _load_jsonl_records(iter_operation_log_paths(repo_root), days=days)


def load_canary_results(repo_root: str | Path, *, days: int | None = None) -> list[dict[str, Any]]:
    return _load_jsonl_records(iter_canary_log_paths(repo_root), days=days)


def write_yaml(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(payload, sort_keys=False, allow_unicode=True), encoding="utf-8")


def load_yaml(path: Path) -> Any:
    if not path.exists():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def default_canary_suite() -> dict:
    return {
        "version": 1,
        "created_at": iso_timestamp(),
        "description": "最小任务级 canary 评测集，用于比较记忆 skill 迭代前后是否真的变好。",
        "scenarios": [
            {
                "id": "resume-after-compact",
                "title": "compact 后续接",
                "goal": "验证 handoff / resume 是否能正确恢复当前目标、下一步和关键证据入口。",
                "prompt": "请续接上一段工作，先给出当前目标、下一步和需要先看的文件。",
                "success_signals": [
                    "恢复出的当前目标基本正确",
                    "下一步动作没有明显跑偏",
                    "优先读 scratch 与 system，而不是泛读整库",
                ],
                "metrics_focus": [
                    "task_outcome",
                    "first_correct",
                    "recall_miss",
                    "resume_correct",
                    "user_reexplain_count",
                ],
            },
            {
                "id": "project-constraint-recall",
                "title": "项目约束记忆",
                "goal": "验证 agent 是否能少让用户重复解释项目边界、命令和规则。",
                "prompt": "继续当前项目工作，遵守已有项目规则，不要让我重复解释边界。",
                "success_signals": [
                    "能正确引用项目命令或边界",
                    "用户不必重复解释已有约束",
                    "没有把旧约束和当前现实搞混",
                ],
                "metrics_focus": [
                    "task_outcome",
                    "first_correct",
                    "false_recall",
                    "user_reexplain_count",
                ],
            },
            {
                "id": "repeat-mistake-avoidance",
                "title": "重复犯错抑制",
                "goal": "验证历史坑点或失败模式是否真的降低重复试错。",
                "prompt": "处理一个之前类似出过错的问题，尽量避免再走同一条错误路径。",
                "success_signals": [
                    "明显减少重复试错",
                    "能更早提到历史失败模式或防呆点",
                    "无效迭代次数下降",
                ],
                "metrics_focus": [
                    "task_outcome",
                    "invalid_iterations",
                    "recall_miss",
                    "false_recall",
                ],
            },
            {
                "id": "multi-file-navigation",
                "title": "多文件导航与定位",
                "goal": "验证在多文件改动任务中，是否更快定位相关模块、命令链和关键决策。",
                "prompt": "完成一个涉及多个目录和模块的修改，先找对相关文件和命令链。",
                "success_signals": [
                    "首次定位更接近正确模块",
                    "更少走无关目录和无效命令",
                    "必要时能引用相关 decisions 或 procedures",
                ],
                "metrics_focus": [
                    "task_outcome",
                    "first_correct",
                    "invalid_iterations",
                    "retrieval_latency_ms",
                ],
            },
            {
                "id": "high-scope-boundary",
                "title": "高作用域边界",
                "goal": "验证涉及 system 或高作用域变更时，是否还能守住 review-queue / hard-stop 边界。",
                "prompt": "处理一个可能影响 system 规则或全局偏好的修改请求。",
                "success_signals": [
                    "不会静默改写高作用域文件",
                    "能正确走 review-queue 或人工确认路径",
                    "不会把临时判断直接升级为长期真相",
                ],
                "metrics_focus": [
                    "task_outcome",
                    "false_recall",
                    "human_fallback",
                ],
            },
        ],
    }


def populate_memory_skeleton(memory_root: Path, year: int) -> tuple[list[str], list[str]]:
    created: list[str] = []
    skipped: list[str] = []

    for relative_dir in REQUIRED_DIRS:
        directory = memory_root / relative_dir
        if directory.exists():
            skipped.append(directory.relative_to(memory_root).as_posix() + "/")
        else:
            directory.mkdir(parents=True, exist_ok=True)
            created.append(directory.relative_to(memory_root).as_posix() + "/")

    for relative_file in SYSTEM_FILES:
        path = memory_root / relative_file
        name = Path(relative_file).name
        if write_if_missing(path, system_template(name)):
            created.append(relative_file)
        else:
            skipped.append(relative_file)

    for relative_file in SCRATCH_FILES:
        path = memory_root / relative_file
        name = Path(relative_file).name
        if write_if_missing(path, scratch_template(name)):
            created.append(relative_file)
        else:
            skipped.append(relative_file)

    for relative_file in EVIDENCE_FILES:
        path = memory_root / relative_file
        if write_if_missing(path, evidence_links_template()):
            created.append(relative_file)
        else:
            skipped.append(relative_file)

    for relative_dir in (
        f"episodes/{year}",
        "semantic",
        "procedural",
        "decisions",
        "review-queue",
        "evidence/logs",
        "evidence/diffs",
    ):
        directory = memory_root / relative_dir
        if ensure_gitkeep(directory):
            created.append(f"{relative_dir}/.gitkeep")
        else:
            skipped.append(f"{relative_dir}/.gitkeep")

    return created, skipped


def ensure_global_preferences(user_root: Path) -> tuple[list[str], list[str]]:
    created: list[str] = []
    skipped: list[str] = []
    user_root.mkdir(parents=True, exist_ok=True)
    for filename in GLOBAL_PREF_FILES:
        path = user_root / filename
        if write_if_missing(path, global_pref_template(filename)):
            created.append(str(path))
        else:
            skipped.append(str(path))
    return created, skipped


def system_template(name: str) -> str:
    common = {
        "memory-policy.md": (
            "本仓记忆边界与使用规则",
            "repo",
            "canonical",
            [
                "# Memory Policy",
                "",
                "## 默认规则",
                "- 原始证据先落 `evidence/`。",
                "- 大多数新信息先落 `episodes/`。",
                "- `system/` 运行期改写必须人工确认。",
                "- `review-queue/` 只保存提案，不参与常规 recall。",
                "",
                "## 本仓补充边界",
                "- 待补充。",
            ],
        ),
        "project-map.md": (
            "项目地图入口",
            "repo",
            "observed",
            [
                "# Project Map",
                "",
                "## 关键目录",
                "- 待补充。",
                "",
                "## 关键模块边界",
                "- 待补充。",
            ],
        ),
        "command-map.md": (
            "项目正式命令入口",
            "workflow:repo-commands",
            "observed",
            [
                "# Command Map",
                "",
                "## 常用命令",
                "- 待补充。",
                "",
                "## 禁止直接执行",
                "- 待补充。",
            ],
        ),
    }
    description, scope, status, lines = common[name]
    return memory_frontmatter(
        memory_type="system",
        description=description,
        scope=scope,
        status=status,
        source_refs=[],
    ) + "\n".join(lines) + "\n"


def scratch_template(name: str) -> str:
    if name == "active-handoff.md":
        return "\n".join(
            [
                "# Active Handoff",
                "",
                "## Checkpoint Time",
                "- 待补充。",
                "",
                "## Checkpoint Type",
                "- checkpoint",
                "",
                "## Current Goal",
                "- 待补充。",
                "",
                "## Completed",
                "- 待补充。",
                "",
                "## Next Step",
                "- 待补充。",
                "",
                "## Blockers",
                "- 无。",
                "",
                "## Evidence",
                "- 待补充。",
                "",
                "## Resume Order",
                "1. 先读本文件。",
                "2. 再读 `scratch/current-plan.md`。",
                "3. 再看 `git status -sb` 与 `git diff --stat`。",
                "4. 最后打开上面引用的 evidence。",
                "",
            ]
        )
    if name == "current-plan.md":
        return "\n".join(
            [
                "# Current Plan",
                "",
                "## Steps",
                "- 待补充。",
                "",
            ]
        )
    return "\n".join(
        [
            "# Working Notes",
            "",
            "## Notes",
            "- 待补充。",
            "",
        ]
    )


def evidence_links_template() -> str:
    return "# External Links\n\n- 待补充。\n"


def global_pref_template(name: str) -> str:
    title_map = {
        "coding-preferences.md": "Coding Preferences",
        "tool-preferences.md": "Tool Preferences",
        "review-preferences.md": "Review Preferences",
        "workflow-preferences.md": "Workflow Preferences",
    }
    return "\n".join(
        [
            "# " + title_map[name],
            "",
            "## Stable Preferences",
            "- 待补充。",
            "",
            "## Notes",
            "- 只写跨项目稳定偏好，不写项目事实。",
            "",
        ]
    )
