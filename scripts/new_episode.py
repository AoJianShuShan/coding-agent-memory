#!/usr/bin/env python3

from __future__ import annotations

import argparse
from pathlib import Path

from memory_common import (
    current_year,
    memory_frontmatter,
    repo_memory_root,
    slugify,
    timestamp_slug,
    write_if_missing,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="创建一条 episode 记录。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument("--title", required=True, help="任务标题")
    parser.add_argument("--summary", required=True, help="结果摘要")
    parser.add_argument(
        "--category",
        choices=("task", "incident", "refactor", "debug"),
        default="task",
        help="episode 类别",
    )
    parser.add_argument(
        "--status",
        choices=("success", "partial", "failed"),
        default="success",
        help="任务结果状态",
    )
    parser.add_argument(
        "--evidence-ref",
        action="append",
        default=[],
        help="可重复，写入 source_refs",
    )
    parser.add_argument(
        "--candidate-target",
        action="append",
        default=[],
        help="可重复，记录候选升级目标",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    memory_root = repo_memory_root(args.repo_root)
    if not memory_root.exists():
        print(f"[ERROR] memory root not found: {memory_root}")
        return 1

    year = current_year()
    slug = slugify(args.title)
    filename = f"{args.category}-{timestamp_slug()}-{slug}.md"
    path = memory_root / "episodes" / str(year) / filename
    targets = "\n".join(f"- {item}" for item in args.candidate_target) or "- 无"
    evidence = "\n".join(f"- {item}" for item in args.evidence_ref) or "- 待补充"

    body = "\n".join(
        [
            f"# {args.title}",
            "",
            "## 目标",
            f"- {args.title}",
            "",
            "## 结果",
            f"- {args.summary}",
            f"- 状态：{args.status}",
            "",
            "## 关键动作",
            "- 待补充。",
            "",
            "## 证据引用",
            evidence,
            "",
            "## 教训",
            "- 待补充。",
            "",
            "## 候选升级",
            targets,
            "",
        ]
    )
    content = memory_frontmatter(
        memory_type="episodic",
        description=args.title,
        scope=f"task:{slug}",
        status="observed",
        source_refs=args.evidence_ref,
    ) + body

    if write_if_missing(path, content):
        print(f"[OK] created episode: {path}")
        return 0
    print(f"[ERROR] episode already exists: {path}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
