#!/usr/bin/env python3

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="为手动 compact 后快速输出标准恢复摘要。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument(
        "--notes-limit",
        type=int,
        default=5,
        help="working-notes 最多展示多少条最新记录",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    resume_script = Path(__file__).resolve().with_name("resume_memory.py")
    command = [
        sys.executable,
        str(resume_script),
        "--repo-root",
        args.repo_root,
        "--notes-limit",
        str(args.notes_limit),
    ]
    result = subprocess.run(command, check=False)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
