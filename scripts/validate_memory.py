#!/usr/bin/env python3

from __future__ import annotations

import argparse

from memory_common import (
    FRONTMATTER_REQUIRED_KEYS,
    LEGACY_SYSTEM_FILES,
    LONG_TERM_DIRS,
    MEMORY_INIT_LOCK_NAME,
    REQUIRED_DIRS,
    ROOT_INIT_LOCK_NAME,
    SCRATCH_FILES,
    SYSTEM_FILES,
    append_operation_audit,
    canary_suite_path,
    load_frontmatter,
    memory_init_lock_path,
    repo_has_git_history_for_path,
    repo_root_path,
    repo_memory_root,
    root_init_lock_path,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="校验 .agent-memory 结构与最小 schema。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument(
        "--max-system-lines",
        type=int,
        default=120,
        help="system 文件最大建议行数，超过则警告",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = repo_root_path(args.repo_root)
    memory_root = repo_memory_root(repo_root)
    repo_lock = root_init_lock_path(repo_root)
    memory_lock = memory_init_lock_path(memory_root)
    errors: list[str] = []
    warnings: list[str] = []

    if not memory_root.exists():
        print(f"[ERROR] memory root not found: {memory_root}")
        return 1

    if not repo_lock.exists():
        errors.append(f"缺少初始化锁: {ROOT_INIT_LOCK_NAME}")
    if not memory_lock.exists():
        errors.append(f"缺少初始化锁: {memory_root.relative_to(repo_root).as_posix()}/{MEMORY_INIT_LOCK_NAME}")
    if not repo_lock.exists() and repo_has_git_history_for_path(repo_root, ROOT_INIT_LOCK_NAME):
        warnings.append("git 历史里存在 repo-root 初始化锁，但当前文件缺失；建议先用 repair 或 git 恢复。")
    if not memory_lock.exists() and repo_has_git_history_for_path(
        repo_root, f".agent-memory/{MEMORY_INIT_LOCK_NAME}"
    ):
        warnings.append("git 历史里存在 memory-root 初始化锁，但当前文件缺失；建议先用 repair 或 git 恢复。")

    for relative_dir in REQUIRED_DIRS:
        if not (memory_root / relative_dir).exists():
            errors.append(f"缺少目录: {relative_dir}/")

    for relative_file in (*SYSTEM_FILES, *SCRATCH_FILES, "evidence/links.md"):
        if not (memory_root / relative_file).exists():
            errors.append(f"缺少文件: {relative_file}")

    suite_path = canary_suite_path(repo_root)
    if not suite_path.exists():
        warnings.append("缺少 evidence/canary-suite.yaml；旧项目可用 repair_memory.py 或 init_canary_suite.py 补齐自动评测骨架。")

    if (memory_root / "user" / "profile.md").exists():
        errors.append("发现不再推荐的 repo-local user/profile.md")

    for relative_file in LEGACY_SYSTEM_FILES:
        if (memory_root / relative_file).exists():
            warnings.append(
                f"发现 legacy 文件 {relative_file}；新的运行热态应改用 scratch/active-handoff.md，而不是继续依赖 system/。"
            )

    for relative_dir in LONG_TERM_DIRS:
        target = memory_root / relative_dir
        if not target.exists():
            continue
        for path in sorted(target.rglob("*.md")):
            relative_path = path.relative_to(memory_root).as_posix()
            if relative_path in LEGACY_SYSTEM_FILES:
                continue
            data, _ = load_frontmatter(path)
            missing = [key for key in FRONTMATTER_REQUIRED_KEYS if key not in data]
            if missing:
                errors.append(
                    f"{relative_path} 缺少 frontmatter 字段: {', '.join(missing)}"
                )
            if relative_dir == "system":
                line_count = len(path.read_text(encoding="utf-8").splitlines())
                if line_count > args.max_system_lines:
                    warnings.append(
                        f"{relative_path} 共有 {line_count} 行，system 文件可能过厚"
                    )

    print(f"[INFO] checked: {memory_root}")
    if warnings:
        print("[WARNINGS]")
        for item in warnings:
            print(f"  - {item}")
    if errors:
        append_operation_audit(
            repo_root,
            event_type="validate",
            result="error",
            trigger_reason="schema-check",
            read_paths=[repo_lock, memory_lock, *SYSTEM_FILES, *SCRATCH_FILES, "evidence/links.md", suite_path, *REQUIRED_DIRS],
            metadata={"warnings_count": len(warnings), "errors_count": len(errors)},
        )
        print("[ERRORS]")
        for item in errors:
            print(f"  - {item}")
        return 1
    append_operation_audit(
        repo_root,
        event_type="validate",
        result="success",
        trigger_reason="schema-check",
        read_paths=[repo_lock, memory_lock, *SYSTEM_FILES, *SCRATCH_FILES, "evidence/links.md", suite_path, *REQUIRED_DIRS],
        metadata={"warnings_count": len(warnings), "errors_count": 0},
    )
    print("[OK] validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
