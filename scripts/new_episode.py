#!/usr/bin/env python3

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from memory_common import (
    append_operation_audit,
    canary_suite_path,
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
    parser.add_argument(
        "--auto-canary",
        dest="auto_canary",
        action="store_true",
        help="强制在创建 episode 后自动追加一条粗粒度 canary 结果。",
    )
    parser.add_argument(
        "--no-auto-canary",
        dest="auto_canary",
        action="store_false",
        help="关闭默认自动 canary 记录。",
    )
    parser.add_argument("--canary-variant", help="自动 canary 的版本标签；未传时默认 working-YYYYMMDD")
    parser.add_argument(
        "--canary-outcome",
        choices=("success", "partial", "failed"),
        default="success",
        help="自动 canary 的任务结果，默认 success",
    )
    parser.add_argument("--canary-scenario-id", help="显式指定自动 canary 的场景 id")
    parser.add_argument("--canary-notes", help="自动 canary 的补充说明")
    parser.set_defaults(auto_canary=None)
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
        suite_exists = canary_suite_path(args.repo_root).exists()
        should_auto_canary = args.auto_canary if args.auto_canary is not None else suite_exists
        auto_canary_status = "disabled"

        if should_auto_canary and suite_exists:
            auto_canary_script = Path(__file__).resolve().with_name("auto_canary_record.py")
            command = [
                sys.executable,
                str(auto_canary_script),
                "--repo-root",
                args.repo_root,
                "--title",
                args.title,
                "--summary",
                args.summary,
                "--task-outcome",
                args.canary_outcome,
            ]
            if args.canary_variant:
                command.extend(["--variant", args.canary_variant])
            if args.canary_scenario_id:
                command.extend(["--scenario-id", args.canary_scenario_id])
            if args.canary_notes:
                command.extend(["--notes", args.canary_notes])
            for item in args.evidence_ref:
                command.extend(["--evidence-ref", item])
            result = subprocess.run(command, check=False)
            if result.returncode != 0:
                auto_canary_status = "failed"
                print("[WARN] auto canary record failed")
            else:
                auto_canary_status = "recorded"
        elif should_auto_canary and not suite_exists:
            auto_canary_status = "missing-suite"
            print("[INFO] canary suite missing, skip auto canary")

        append_operation_audit(
            args.repo_root,
            event_type="new_episode",
            result="success",
            trigger_reason=args.title,
            write_paths=[path],
            metadata={
                "category": args.category,
                "status": args.status,
                "candidate_targets": args.candidate_target,
                "auto_canary": auto_canary_status,
            },
        )
        print(f"[OK] created episode: {path}")
        return 0
    append_operation_audit(
        args.repo_root,
        event_type="new_episode",
        result="error",
        trigger_reason=args.title,
        write_paths=[path],
        metadata={"category": args.category, "status": args.status},
    )
    print(f"[ERROR] episode already exists: {path}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
