#!/usr/bin/env python3

from __future__ import annotations

import argparse

from memory_common import (
    current_year,
    append_operation_audit,
    canary_suite_path,
    default_canary_suite,
    global_user_root,
    init_lock_content,
    memory_init_lock_path,
    memory_root_has_content,
    overwrite,
    populate_memory_skeleton,
    repo_has_git_history_for_path,
    repo_root_path,
    repo_memory_root,
    root_init_lock_path,
    write_yaml,
    ROOT_INIT_LOCK_NAME,
    MEMORY_ROOT_NAME,
    MEMORY_INIT_LOCK_NAME,
    ensure_global_preferences,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="初始化 repo-local .agent-memory 骨架。")
    parser.add_argument("--repo-root", required=True, help="目标项目根目录")
    parser.add_argument(
        "--year",
        type=int,
        default=current_year(),
        help="episodes 目录年份，默认当前年份",
    )
    parser.add_argument(
        "--init-global-preferences",
        action="store_true",
        help="显式创建 ~/.agent-memory/user/ 下的偏好模板",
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

    if repo_lock.exists() or memory_lock.exists():
        append_operation_audit(
            repo_root,
            event_type="init",
            result="error",
            trigger_reason="already-initialized",
            write_paths=[repo_lock, memory_lock],
        )
        print("[ERROR] 该项目已经初始化过 .agent-memory，禁止再次执行 init。")
        print("        如只是缺文件或缺目录，请改用 repair_memory.py。")
        return 1

    if memory_root_has_content(memory_root):
        append_operation_audit(
            repo_root,
            event_type="init",
            result="error",
            trigger_reason="dirty-memory-root-without-lock",
            write_paths=[memory_root],
        )
        print("[ERROR] 检测到已有 .agent-memory 内容，但缺少初始化锁。")
        print("        这是脏状态，禁止继续 init；请先检查现有内容，再考虑 repair 或从 git 恢复。")
        return 1

    history_hits: list[str] = []
    if repo_has_git_history_for_path(repo_root, ROOT_INIT_LOCK_NAME):
        history_hits.append(ROOT_INIT_LOCK_NAME)
    if repo_has_git_history_for_path(repo_root, f"{MEMORY_ROOT_NAME}/{MEMORY_INIT_LOCK_NAME}"):
        history_hits.append(f"{MEMORY_ROOT_NAME}/{MEMORY_INIT_LOCK_NAME}")
    if history_hits:
        append_operation_audit(
            repo_root,
            event_type="init",
            result="error",
            trigger_reason="git-history-shows-previous-init",
            metadata={"history_hits": history_hits},
        )
        print("[ERROR] git 历史显示该项目曾经初始化过 memory。")
        for item in history_hits:
            print(f"        - {item}")
        print("        即使当前锁文件丢失，也不允许再次 init；请从 git 恢复锁文件或走 repair。")
        return 1

    created, skipped = populate_memory_skeleton(memory_root, args.year)
    overwrite(repo_lock, init_lock_content(repo_root=repo_root, memory_root=memory_root, layer="repo-root"))
    overwrite(memory_lock, init_lock_content(repo_root=repo_root, memory_root=memory_root, layer="memory-root"))
    created.extend(
        [
            repo_lock.relative_to(repo_root).as_posix(),
            memory_lock.relative_to(repo_root).as_posix(),
        ]
    )

    suite_path = canary_suite_path(repo_root)
    if suite_path.exists():
        skipped.append(suite_path.relative_to(memory_root).as_posix())
    else:
        write_yaml(suite_path, default_canary_suite())
        created.append(suite_path.relative_to(memory_root).as_posix())

    if args.init_global_preferences:
        user_root = global_user_root(args.global_user_root)
        pref_created, pref_skipped = ensure_global_preferences(user_root)
        created.extend(pref_created)
        skipped.extend(pref_skipped)

    append_operation_audit(
        repo_root,
        event_type="init",
        result="success",
        trigger_reason="bootstrap-memory-root",
        write_paths=created,
        metadata={
            "created_count": len(created),
            "skipped_count": len(skipped),
            "init_global_preferences": args.init_global_preferences,
            "init_canary_suite": True,
        },
    )

    print(f"[OK] memory root: {memory_root}")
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
