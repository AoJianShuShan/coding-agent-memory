#!/usr/bin/env python3

from __future__ import annotations

import argparse
from collections import Counter

from memory_common import load_operation_events, overwrite, repo_memory_root, timestamp_slug


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="汇总 .agent-memory 的使用审计日志，判断 skill 是否真的在工作。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument(
        "--days",
        type=int,
        default=30,
        help="统计最近多少天的事件，默认 30",
    )
    parser.add_argument(
        "--top-paths",
        type=int,
        default=10,
        help="最多展示多少条高频读写路径",
    )
    parser.add_argument(
        "--write-report",
        action="store_true",
        help="把报告写入 scratch/usage-report-*.md",
    )
    return parser.parse_args()


def render_counter(counter: Counter[str], top_n: int) -> list[str]:
    if not counter:
        return ["- 无"]
    return [f"- {name}: {value}" for name, value in counter.most_common(top_n)]


def usage_interpretation(event_counts: Counter[str], total_events: int) -> list[str]:
    if total_events == 0:
        return [
            "近窗口内没有任何可观测事件，skill 实际使用不可见。",
            "在这种状态下，继续优化记忆策略基本都会退化成体感优化。",
        ]

    turn_use_count = event_counts.get("turn_use", 0)
    closure_count = event_counts.get("checkpoint", 0) + event_counts.get("resume", 0) + event_counts.get("new_episode", 0)
    canary_count = event_counts.get("canary_auto_record", 0) + event_counts.get("canary_record", 0)
    notes: list[str] = []
    if turn_use_count == 0:
        notes.append("存在离散脚本调用，但默认 mini-resume 还没有显式进入可审计链路。")
    else:
        notes.append("`turn_use` 已经可见，默认 mini-resume 不再是纯约定。")

    if turn_use_count > 0 and closure_count == 0:
        notes.append("当前以浅层读取为主，还没有形成 `checkpoint / resume / episode` 的使用闭环。")
    elif closure_count > 0:
        notes.append("已经出现读取之后的后续动作，说明 skill 至少形成了部分工作链路。")

    if event_counts.get("new_episode", 0) == 0 and total_events > 0:
        notes.append("长期沉淀仍然偏弱，容易出现“有读取、有热态、但没有长期积累”。")
    elif canary_count == 0:
        notes.append("已经有任务收尾，但还没有任务级 canary 记录，前后版本仍然难以比较。")
    else:
        notes.append("任务级 canary 已经可见，后续可以比较版本前后是否真的变好。")

    return notes


def main() -> int:
    args = parse_args()
    memory_root = repo_memory_root(args.repo_root)
    if not memory_root.exists():
        print(f"[ERROR] memory root not found: {memory_root}")
        return 1

    events = load_operation_events(args.repo_root, days=args.days)
    event_counts = Counter()
    result_counts = Counter()
    read_counts = Counter()
    write_counts = Counter()
    active_days = set()
    thread_ids = set()
    last_timestamp = ""

    for event in events:
        event_type = str(event.get("event_type", "")).strip() or "(unknown)"
        result = str(event.get("result", "")).strip() or "(unknown)"
        event_counts[event_type] += 1
        result_counts[result] += 1

        timestamp = str(event.get("timestamp", "")).strip()
        if timestamp:
            active_days.add(timestamp[:10])
            if timestamp > last_timestamp:
                last_timestamp = timestamp

        thread_id = str(event.get("thread_id", "")).strip()
        if thread_id:
            thread_ids.add(thread_id)

        for path in event.get("read_paths", []):
            if isinstance(path, str) and path:
                read_counts[path] += 1
        for path in event.get("write_paths", []):
            if isinstance(path, str) and path:
                write_counts[path] += 1

    report = "\n".join(
        [
            "# Usage Report",
            "",
            "## Scope",
            "- 这是第一版使用可观测性报告，重点回答 skill 是否真的在工作。",
            f"- 统计窗口：最近 {args.days} 天。",
            "",
            "## Metrics",
            f"- operation_events: {len(events)}",
            f"- active_days: {len(active_days)}",
            f"- thread_ids: {len(thread_ids)}",
            f"- last_event_at: {last_timestamp or '无'}",
            "",
            "## Event Counts",
            *render_counter(event_counts, 20),
            "",
            "## Result Counts",
            *render_counter(result_counts, 10),
            "",
            "## Top Read Paths",
            *render_counter(read_counts, args.top_paths),
            "",
            "## Top Write Paths",
            *render_counter(write_counts, args.top_paths),
            "",
            "## Interpretation",
            *(f"- {item}" for item in usage_interpretation(event_counts, len(events))),
            "",
            "## Next Step",
            "- 如果 `turn_use` 仍为 0，先把显式 mini-resume 真正纳入日常使用。",
            "- 如果 `turn_use` 已有但 `new_episode` 仍为 0，下一步应补任务收尾闭环。",
            "- 这一层只能回答“有没有在工作”，还不能替代任务级 canary 评测。",
            "",
        ]
    )

    print(report)
    if args.write_report:
        report_path = memory_root / "scratch" / f"usage-report-{timestamp_slug()}.md"
        overwrite(report_path, report + "\n")
        print(f"[OK] wrote report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
