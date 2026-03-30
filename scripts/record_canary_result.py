#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from memory_common import (
    append_operation_audit,
    canary_runs_log_path,
    canary_suite_path,
    iso_timestamp,
    load_yaml,
    repo_memory_root,
)


TRI_STATE = ("yes", "no", "na")
TASK_OUTCOMES = ("success", "partial", "failed")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="记录一次 canary 任务结果，用于版本前后对比。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument("--scenario-id", required=True, help="canary 场景 id")
    parser.add_argument("--variant", required=True, help="版本或候选标签，例如 baseline-20260330 / candidate-observability")
    parser.add_argument(
        "--task-outcome",
        choices=TASK_OUTCOMES,
        required=True,
        help="任务结果：success / partial / failed",
    )
    parser.add_argument("--first-correct", choices=TRI_STATE, default="na", help="首次方向是否基本正确")
    parser.add_argument("--invalid-iterations", type=int, default=0, help="无效迭代次数")
    parser.add_argument("--recall-miss", choices=TRI_STATE, default="na", help="是否出现该召回未召回")
    parser.add_argument("--false-recall", choices=TRI_STATE, default="na", help="是否出现误召回或误引用")
    parser.add_argument("--user-reexplain-count", type=int, default=0, help="用户重复解释背景的次数")
    parser.add_argument("--resume-correct", choices=TRI_STATE, default="na", help="如果是续接类任务，恢复是否正确")
    parser.add_argument("--human-fallback", choices=TRI_STATE, default="na", help="是否需要明显人工回退/纠正")
    parser.add_argument("--retrieval-latency-ms", type=int, help="手工记录的检索延迟，未知可不填")
    parser.add_argument("--notes", default="", help="补充说明")
    parser.add_argument("--evidence-ref", action="append", default=[], help="相关证据引用，可重复")
    return parser.parse_args()


def find_scenario(suite: dict, scenario_id: str) -> dict | None:
    scenarios = suite.get("scenarios", [])
    if not isinstance(scenarios, list):
        return None
    for item in scenarios:
        if isinstance(item, dict) and item.get("id") == scenario_id:
            return item
    return None


def main() -> int:
    args = parse_args()
    memory_root = repo_memory_root(args.repo_root)
    if not memory_root.exists():
        print(f"[ERROR] memory root not found: {memory_root}")
        return 1

    suite_path = canary_suite_path(args.repo_root)
    suite = load_yaml(suite_path)
    scenario = find_scenario(suite, args.scenario_id)
    if scenario is None:
        append_operation_audit(
            args.repo_root,
            event_type="canary_record",
            result="error",
            trigger_reason=args.scenario_id,
            read_paths=[suite_path],
        )
        print(f"[ERROR] scenario not found in suite: {args.scenario_id}")
        print(f"        suite path: {suite_path}")
        return 1

    log_path = canary_runs_log_path(args.repo_root)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "timestamp": iso_timestamp(),
        "thread_id": os.environ.get("CODEX_THREAD_ID", ""),
        "repo_root": Path(args.repo_root).expanduser().resolve().as_posix(),
        "scenario_id": args.scenario_id,
        "scenario_title": scenario.get("title", args.scenario_id),
        "variant": args.variant,
        "task_outcome": args.task_outcome,
        "first_correct": args.first_correct,
        "invalid_iterations": args.invalid_iterations,
        "recall_miss": args.recall_miss,
        "false_recall": args.false_recall,
        "user_reexplain_count": args.user_reexplain_count,
        "resume_correct": args.resume_correct,
        "human_fallback": args.human_fallback,
        "retrieval_latency_ms": args.retrieval_latency_ms,
        "notes": args.notes.strip(),
        "evidence_refs": args.evidence_ref,
    }
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")

    append_operation_audit(
        args.repo_root,
        event_type="canary_record",
        result="success",
        trigger_reason=args.scenario_id,
        read_paths=[suite_path],
        write_paths=[log_path],
        metadata={"variant": args.variant, "task_outcome": args.task_outcome},
    )
    print(f"[OK] recorded canary result: {log_path}")
    print(f"scenario_id={args.scenario_id}")
    print(f"variant={args.variant}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
