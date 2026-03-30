#!/usr/bin/env python3

from __future__ import annotations

import argparse

from memory_common import append_operation_audit, repo_memory_root, review_frontmatter, slugify, timestamp_slug, write_if_missing


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="向 review-queue 写入一条提案。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument("--target", required=True, help="拟写入目标，例如 system/project-map.md")
    parser.add_argument("--reason", required=True, help="提案原因")
    parser.add_argument(
        "--risk-level",
        choices=("low", "medium", "high"),
        help="风险级别；未传时按 target 自动推断",
    )
    parser.add_argument(
        "--source-ref",
        action="append",
        default=[],
        help="可重复，写入 source_refs",
    )
    parser.add_argument("--title", help="提案标题；默认从 target 生成")
    return parser.parse_args()


def infer_risk_level(target: str) -> str:
    lowered = target.lower()
    if lowered.startswith("system/") or ".agent-memory/user/" in lowered or lowered.startswith("user/"):
        return "high"
    if lowered.startswith("decisions/"):
        return "medium"
    return "medium"


def main() -> int:
    args = parse_args()
    memory_root = repo_memory_root(args.repo_root)
    if not memory_root.exists():
        print(f"[ERROR] memory root not found: {memory_root}")
        return 1

    title = args.title or args.target
    risk = args.risk_level or infer_risk_level(args.target)
    slug = slugify(title)
    path = memory_root / "review-queue" / f"{timestamp_slug()}-{slug}.md"
    body = "\n".join(
        [
            f"# {title}",
            "",
            "## Why",
            f"- {args.reason}",
            "",
            "## Suggested Action",
            f"- 目标：{args.target}",
            f"- 风险：{risk}",
            "",
            "## Evidence",
            *(f"- {item}" for item in args.source_ref),
            "" if args.source_ref else "- 待补充",
            "",
        ]
    )
    content = review_frontmatter(
        proposed_target=args.target,
        reason=args.reason,
        risk_level=risk,
        source_refs=args.source_ref,
    ) + body

    if write_if_missing(path, content):
        append_operation_audit(
            args.repo_root,
            event_type="propose_change",
            result="success",
            trigger_reason=args.target,
            write_paths=[path],
            metadata={"risk_level": risk, "source_refs_count": len(args.source_ref)},
        )
        print(f"[OK] created proposal: {path}")
        return 0
    append_operation_audit(
        args.repo_root,
        event_type="propose_change",
        result="error",
        trigger_reason=args.target,
        write_paths=[path],
        metadata={"risk_level": risk, "source_refs_count": len(args.source_ref)},
    )
    print(f"[ERROR] proposal already exists: {path}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
