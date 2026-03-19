#!/usr/bin/env python3

from __future__ import annotations

import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Iterable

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
