#!/usr/bin/env python3

from __future__ import annotations

import argparse

from memory_common import append_operation_audit, canary_suite_path, default_canary_suite, repo_memory_root, write_yaml


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="初始化项目级 canary 评测场景集。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument(
        "--force",
        action="store_true",
        help="覆盖已有 canary suite",
    )
    return parser.parse_args()

def main() -> int:
    args = parse_args()
    memory_root = repo_memory_root(args.repo_root)
    if not memory_root.exists():
        print(f"[ERROR] memory root not found: {memory_root}")
        return 1

    path = canary_suite_path(args.repo_root)
    if path.exists() and not args.force:
        append_operation_audit(
            args.repo_root,
            event_type="canary_init",
            result="error",
            trigger_reason="suite-already-exists",
            write_paths=[path],
        )
        print(f"[ERROR] canary suite already exists: {path}")
        print("        如需覆盖，请显式传入 --force。")
        return 1

    write_yaml(path, default_canary_suite())
    append_operation_audit(
        args.repo_root,
        event_type="canary_init",
        result="success",
        trigger_reason="initialize-default-suite",
        write_paths=[path],
        metadata={"force": args.force, "scenario_count": 5},
    )
    print(f"[OK] wrote canary suite: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
