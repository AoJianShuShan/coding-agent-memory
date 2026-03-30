#!/usr/bin/env python3

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from memory_common import append_operation_audit, repo_memory_root, repo_root_path

PLACEHOLDERS = {"待补充。", "无。", "checkpoint", "pre-compact", "handoff"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="输出 .agent-memory 的最小续接摘要，用于 auto compact 后快速恢复。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument(
        "--notes-limit",
        type=int,
        default=5,
        help="working-notes 最多展示多少条最新记录",
    )
    return parser.parse_args()


def parse_sections(path: Path) -> dict[str, list[str]]:
    if not path.exists():
        return {}
    current: str | None = None
    parsed: dict[str, list[str]] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            current = line[3:].strip()
            parsed[current] = []
            continue
        if not current or not line:
            continue
        if line.startswith("- "):
            item = line[2:].strip()
        elif line[0].isdigit() and ". " in line:
            item = line.split(". ", 1)[1].strip()
        else:
            item = line
        if item and item not in PLACEHOLDERS:
            parsed.setdefault(current, []).append(item)
    return parsed


def parse_working_notes(path: Path, limit: int) -> list[str]:
    if not path.exists():
        return []
    notes: list[str] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith("- "):
            item = line[2:].strip()
            if item and item not in PLACEHOLDERS:
                notes.append(item)
    return notes[-limit:]


def run_git(repo_root: Path, *args: str) -> tuple[bool, str]:
    if not (repo_root / ".git").exists():
        return False, "not a git repository"
    result = subprocess.run(
        ["git", "-C", str(repo_root), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return False, result.stderr.strip() or result.stdout.strip()
    return True, result.stdout.strip()


def print_section(title: str, items: list[str], empty: str) -> None:
    print(f"## {title}")
    if items:
        for item in items:
            print(f"- {item}")
    else:
        print(f"- {empty}")
    print("")


def main() -> int:
    args = parse_args()
    repo_root = repo_root_path(args.repo_root)
    memory_root = repo_memory_root(repo_root)
    if not memory_root.exists():
        print(f"[ERROR] memory root not found: {memory_root}")
        return 1

    handoff = parse_sections(memory_root / "scratch" / "active-handoff.md")
    plan = parse_sections(memory_root / "scratch" / "current-plan.md")
    notes = parse_working_notes(memory_root / "scratch" / "working-notes.md", args.notes_limit)

    git_status_ok, git_status = run_git(repo_root, "status", "-sb")
    diff_ok, diff_stat = run_git(repo_root, "diff", "--stat")

    print("# Resume Memory")
    print("")
    print_section("Current Goal", handoff.get("Current Goal", []), "未记录。")
    print_section("Completed", handoff.get("Completed", []), "未记录。")
    print_section("Next Step", handoff.get("Next Step", []), "未记录。")
    print_section("Blockers", handoff.get("Blockers", []), "无。")
    print_section("Evidence", handoff.get("Evidence", []), "未记录。")
    print_section("Current Plan", plan.get("Steps", []), "未记录。")
    print_section("Recent Notes", notes, "无。")

    print("## Git Status")
    if git_status_ok and git_status:
        print(git_status)
    elif git_status_ok:
        print("(clean)")
    else:
        print(f"(unavailable) {git_status or 'not a git repository'}")
    print("")

    print("## Git Diff Stat")
    if diff_ok and diff_stat:
        print(diff_stat)
    elif diff_ok:
        print("(no unstaged diff)")
    else:
        print(f"(unavailable) {diff_stat or 'not a git repository'}")
    print("")

    print("## Resume Order")
    print("1. 先读 Current Goal / Next Step。")
    print("2. 再看 Current Plan 与 Recent Notes。")
    print("3. 再对照 Git Status / Git Diff Stat。")
    print("4. 最后打开 Evidence 里提到的原始材料。")
    append_operation_audit(
        repo_root,
        event_type="resume",
        result="success",
        trigger_reason="explicit-resume",
        read_paths=[
            memory_root / "scratch" / "active-handoff.md",
            memory_root / "scratch" / "current-plan.md",
            memory_root / "scratch" / "working-notes.md",
        ],
        metadata={
            "notes_limit": args.notes_limit,
            "git_status_available": git_status_ok,
            "git_diff_available": diff_ok,
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
