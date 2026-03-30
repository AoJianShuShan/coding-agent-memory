#!/usr/bin/env python3

from __future__ import annotations

import argparse
from collections import Counter

from memory_common import (
    FRONTMATTER_REQUIRED_KEYS,
    LEGACY_SYSTEM_FILES,
    LONG_TERM_DIRS,
    append_operation_audit,
    load_frontmatter,
    load_operation_events,
    overwrite,
    repo_memory_root,
    timestamp_slug,
)


def ratio_label(ok: int, total: int, good: str, warn: str, bad: str) -> str:
    if total == 0:
        return "无样本，暂不判断。"
    ratio = ok / total
    if ratio >= 0.9:
        return good
    if ratio >= 0.6:
        return warn
    return bad


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="生成 .agent-memory 的第一版结构/卫生评估报告。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument(
        "--write-report",
        action="store_true",
        help="把报告写入 scratch/evaluation-report-*.md",
    )
    parser.add_argument(
        "--usage-days",
        type=int,
        default=30,
        help="额外汇总最近多少天的 operation audit，默认 30",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    memory_root = repo_memory_root(args.repo_root)
    if not memory_root.exists():
        print(f"[ERROR] memory root not found: {memory_root}")
        return 1

    total_markdown = 0
    frontmatter_ok = 0
    source_refs_ok = 0
    thin_system_ok = 0
    thin_system_total = 0
    stale_count = 0
    queue_count = len(list((memory_root / "review-queue").glob("*.md")))

    for relative_dir in LONG_TERM_DIRS:
        target = memory_root / relative_dir
        if not target.exists():
            continue
        for path in sorted(target.rglob("*.md")):
            relative_path = path.relative_to(memory_root).as_posix()
            if relative_path in LEGACY_SYSTEM_FILES:
                continue
            total_markdown += 1
            data, _ = load_frontmatter(path)
            if all(key in data for key in FRONTMATTER_REQUIRED_KEYS):
                frontmatter_ok += 1
            refs = data.get("source_refs")
            if relative_dir != "system" and isinstance(refs, list) and len(refs) > 0:
                source_refs_ok += 1
            if data.get("status") == "stale":
                stale_count += 1
            if relative_dir == "system":
                thin_system_total += 1
                if len(path.read_text(encoding="utf-8").splitlines()) <= 120:
                    thin_system_ok += 1

    source_ref_denominator = 0
    for relative_dir in ("semantic", "procedural", "decisions", "episodes"):
        target = memory_root / relative_dir
        if target.exists():
            source_ref_denominator += len(list(target.rglob("*.md")))

    frontmatter_message = ratio_label(
        frontmatter_ok,
        total_markdown,
        "frontmatter 覆盖良好，结构化基线稳定。",
        "frontmatter 覆盖一般，建议补齐缺口。",
        "frontmatter 覆盖偏低，结构化程度不足。",
    )
    source_refs_message = ratio_label(
        source_refs_ok,
        source_ref_denominator,
        "source refs 覆盖良好，回源能力可接受。",
        "source refs 覆盖一般，建议补更多证据引用。",
        "source refs 覆盖偏低，回源能力不足。",
    )
    thin_system_message = ratio_label(
        thin_system_ok,
        thin_system_total,
        "system 文件仍然保持轻薄。",
        "部分 system 文件开始变厚，建议尽快拆分。",
        "system 文件明显过厚，常驻层正在失控。",
    )
    if queue_count == 0:
        queue_message = "review queue 当前清空。"
    elif queue_count <= 3:
        queue_message = "review queue backlog 可控，但应在下一次收尾时处理。"
    else:
        queue_message = "review queue backlog 偏高，治理节奏落后于写入节奏。"

    usage_events = load_operation_events(args.repo_root, days=args.usage_days)
    usage_counts = Counter(str(item.get("event_type", "")).strip() or "(unknown)" for item in usage_events)
    canary_count = usage_counts.get("canary_auto_record", 0) + usage_counts.get("canary_record", 0)
    if not usage_events:
        usage_message = f"近 {args.usage_days} 天没有任何可观测操作，skill 实际使用不可见。"
    elif usage_counts.get("turn_use", 0) == 0:
        usage_message = f"近 {args.usage_days} 天存在离散操作，但默认 mini-resume 还没有显式进入审计链路。"
    elif usage_counts.get("new_episode", 0) == 0 and (usage_counts.get("checkpoint", 0) > 0 or usage_counts.get("resume", 0) > 0):
        usage_message = f"近 {args.usage_days} 天运行热态已有使用，但长期沉淀仍偏弱。"
    elif usage_counts.get("new_episode", 0) > 0 and canary_count == 0:
        usage_message = f"近 {args.usage_days} 天已有任务收尾，但还没有任务级 canary 记录，暂时难比较版本前后优劣。"
    else:
        usage_message = f"近 {args.usage_days} 天 usage signals 可见，下一步应结合任务级 canaries 判断是否真的更好用。"

    report = "\n".join(
        [
            "# Evaluation Report",
            "",
            "## Scope",
            "- 这是第一版结构/卫生评估，不替代真实任务 goldens。",
            "",
            "## Metrics",
            f"- markdown_files: {total_markdown}",
            f"- frontmatter_coverage: {frontmatter_ok}/{total_markdown or 1}",
            f"- source_refs_coverage: {source_refs_ok}/{source_ref_denominator or 1}",
            f"- thin_system_files: {thin_system_ok}/{thin_system_total or 1}",
            f"- stale_entries: {stale_count}",
            f"- review_queue_backlog: {queue_count}",
            f"- operation_events_{args.usage_days}d: {len(usage_events)}",
            f"- turn_use_{args.usage_days}d: {usage_counts.get('turn_use', 0)}",
            f"- checkpoint_{args.usage_days}d: {usage_counts.get('checkpoint', 0)}",
            f"- resume_{args.usage_days}d: {usage_counts.get('resume', 0)}",
            f"- new_episode_{args.usage_days}d: {usage_counts.get('new_episode', 0)}",
            f"- canary_records_{args.usage_days}d: {canary_count}",
            "",
            "## Interpretation",
            f"- {frontmatter_message}",
            f"- {source_refs_message}",
            f"- {thin_system_message}",
            f"- {queue_message}",
            f"- {usage_message}",
            "",
            "## Next Step",
            "- 将脚本结果与真实 coding 任务表现一起看。",
            "- 如需任务级评估，补 goldens / canaries，不要只盯文件统计。",
            "",
        ]
    )

    print(report)
    write_paths = []
    if args.write_report:
        report_path = memory_root / "scratch" / f"evaluation-report-{timestamp_slug()}.md"
        overwrite(report_path, report + "\n")
        print(f"[OK] wrote report: {report_path}")
        write_paths.append(report_path)
    append_operation_audit(
        args.repo_root,
        event_type="evaluate",
        result="success",
        trigger_reason="evaluation-scan",
        read_paths=[*LONG_TERM_DIRS, "review-queue", "evidence/logs"],
        write_paths=write_paths,
        metadata={
            "usage_days": args.usage_days,
            "operation_events": len(usage_events),
            "turn_use_events": usage_counts.get("turn_use", 0),
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
