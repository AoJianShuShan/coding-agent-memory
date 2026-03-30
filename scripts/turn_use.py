#!/usr/bin/env python3

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from memory_common import SCRATCH_FILES, SYSTEM_FILES, append_operation_audit, normalize_logged_paths, repo_memory_root, repo_root_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="执行一轮显式 turn-use mini-resume，并记录可观测使用事件。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument(
        "--trigger-reason",
        default="未说明。",
        help="本轮 turn-use 的触发原因，例如当前用户请求或续接原因",
    )
    parser.add_argument(
        "--read-path",
        action="append",
        default=[],
        help="可重复，补记本轮按需读取的 repo 内路径",
    )
    parser.add_argument(
        "--max-file-lines",
        type=int,
        default=120,
        help="每个文件最多展示多少行，避免输出失控",
    )
    return parser.parse_args()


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


def render_file(relative_path: str, path: Path, max_file_lines: int) -> tuple[bool, str]:
    if not path.exists():
        return False, f"## {relative_path}\n(missing)\n"

    lines = path.read_text(encoding="utf-8").splitlines()
    clipped = lines[:max_file_lines]
    suffix = ""
    if len(lines) > max_file_lines:
        suffix = f"\n... (truncated, total_lines={len(lines)})"
    body = "\n".join(clipped)
    return True, f"## {relative_path}\n{body}{suffix}\n"


def resolve_extra_path(repo_root: Path, raw_path: str) -> Path:
    candidate = Path(raw_path).expanduser()
    if candidate.is_absolute():
        return candidate.resolve()
    return (repo_root / candidate).resolve()


def main() -> int:
    args = parse_args()
    repo_root = repo_root_path(args.repo_root)
    memory_root = repo_memory_root(repo_root)
    if not memory_root.exists():
        print(f"[ERROR] memory root not found: {memory_root}")
        return 1

    fixed_paths = [*SYSTEM_FILES, "scratch/active-handoff.md", "scratch/current-plan.md"]
    sections: list[str] = ["# Turn Use", "", "## Trigger Reason", f"- {args.trigger_reason}", ""]
    missing_files: list[str] = []

    for relative_path in fixed_paths:
        ok, rendered = render_file(relative_path, memory_root / relative_path, args.max_file_lines)
        if not ok:
            missing_files.append(relative_path)
        sections.append(rendered)

    if args.read_path:
        sections.extend(["## Extra Read Paths", *(f"- {item}" for item in args.read_path), ""])
        for raw_path in args.read_path:
            resolved = resolve_extra_path(repo_root, raw_path)
            normalized = normalize_logged_paths(repo_root, [raw_path])[0]
            ok, rendered = render_file(normalized, resolved, args.max_file_lines)
            if not ok:
                missing_files.append(normalized)
            sections.append(rendered)

    git_status_ok, git_status = run_git(repo_root, "status", "-sb")
    git_diff_ok, git_diff_stat = run_git(repo_root, "diff", "--stat")
    sections.extend(
        [
            "## Git Status",
            git_status if git_status_ok and git_status else "(clean)" if git_status_ok else f"(unavailable) {git_status or 'not a git repository'}",
            "",
            "## Git Diff Stat",
            git_diff_stat if git_diff_ok and git_diff_stat else "(no unstaged diff)" if git_diff_ok else f"(unavailable) {git_diff_stat or 'not a git repository'}",
            "",
        ]
    )

    print("\n".join(sections))

    append_operation_audit(
        repo_root,
        event_type="turn_use",
        result="error" if missing_files else "success",
        trigger_reason=args.trigger_reason,
        read_paths=[*(memory_root / item for item in fixed_paths), *args.read_path],
        metadata={
            "missing_files": missing_files,
            "extra_read_paths": args.read_path,
            "max_file_lines": args.max_file_lines,
        },
    )
    return 1 if missing_files else 0


if __name__ == "__main__":
    raise SystemExit(main())
