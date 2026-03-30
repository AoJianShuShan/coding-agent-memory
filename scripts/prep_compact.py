#!/usr/bin/env python3

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from memory_common import append_operation_audit


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="为手动 compact 前准备一次标准 pre-compact checkpoint。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument("--goal", required=True, help="当前目标")
    parser.add_argument("--next-step", required=True, help="下一步动作")
    parser.add_argument("--completed", action="append", default=[], help="已完成事项，可重复传入")
    parser.add_argument("--blocker", action="append", default=[], help="当前 blocker，可重复传入")
    parser.add_argument("--evidence", action="append", default=[], help="相关 evidence 路径，可重复传入")
    parser.add_argument("--plan-step", action="append", default=[], help="当前计划步骤，可重复传入")
    parser.add_argument("--note", action="append", default=[], help="追加到 working-notes 的临时记录")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    checkpoint_script = Path(__file__).resolve().with_name("checkpoint_memory.py")
    command = [
        sys.executable,
        str(checkpoint_script),
        "--repo-root",
        args.repo_root,
        "--mode",
        "pre-compact",
        "--goal",
        args.goal,
        "--next-step",
        args.next_step,
    ]

    for option, values in (
        ("--completed", args.completed),
        ("--blocker", args.blocker),
        ("--evidence", args.evidence),
        ("--plan-step", args.plan_step),
        ("--note", args.note),
    ):
        for value in values:
            command.extend([option, value])

    result = subprocess.run(command, check=False)
    append_operation_audit(
        args.repo_root,
        event_type="prep_compact",
        result="success" if result.returncode == 0 else "error",
        trigger_reason="manual-compact-preflight",
        metadata={"returncode": result.returncode},
    )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
