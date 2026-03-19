#!/usr/bin/env python3

from __future__ import annotations

import argparse

from memory_common import (
    current_year,
    ensure_global_preferences,
    global_user_root,
    init_lock_content,
    memory_init_lock_path,
    overwrite,
    populate_memory_skeleton,
    repo_root_path,
    repo_memory_root,
    root_init_lock_path,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="修复已初始化项目的 .agent-memory 缺失骨架，不覆盖已有内容。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument(
        "--year",
        type=int,
        default=current_year(),
        help="episodes 目录年份，默认当前年份",
    )
    parser.add_argument(
        "--init-global-preferences",
        action="store_true",
        help="显式补齐 ~/.agent-memory/user/ 下缺失的偏好模板",
    )
    parser.add_argument(
        "--global-user-root",
        help="覆盖全局偏好目录，默认 ~/.agent-memory/user",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = repo_root_path(args.repo_root)
    memory_root = repo_memory_root(repo_root)
    repo_lock = root_init_lock_path(repo_root)
    memory_lock = memory_init_lock_path(memory_root)

    if not repo_lock.exists() and not memory_lock.exists():
        print("[ERROR] 未检测到初始化锁，不能执行 repair。")
        print("        新项目请先执行 init；旧项目若锁丢失，请先从 git 恢复锁文件。")
        return 1

    created, skipped = populate_memory_skeleton(memory_root, args.year)

    if not repo_lock.exists():
        overwrite(repo_lock, init_lock_content(repo_root=repo_root, memory_root=memory_root, layer="repo-root"))
        created.append(repo_lock.relative_to(repo_root).as_posix())
    else:
        skipped.append(repo_lock.relative_to(repo_root).as_posix())

    if not memory_lock.exists():
        overwrite(memory_lock, init_lock_content(repo_root=repo_root, memory_root=memory_root, layer="memory-root"))
        created.append(memory_lock.relative_to(repo_root).as_posix())
    else:
        skipped.append(memory_lock.relative_to(repo_root).as_posix())

    if args.init_global_preferences:
        user_root = global_user_root(args.global_user_root)
        pref_created, pref_skipped = ensure_global_preferences(user_root)
        created.extend(pref_created)
        skipped.extend(pref_skipped)

    print(f"[OK] repaired memory root: {memory_root}")
    if created:
        print("[CREATED]")
        for item in created:
            print(f"  - {item}")
    if skipped:
        print("[SKIPPED]")
        for item in skipped:
            print(f"  - {item}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
