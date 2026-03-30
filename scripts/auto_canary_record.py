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
    load_operation_events,
    load_yaml,
    now_local,
    repo_memory_root,
)


TRI_STATE = ("yes", "no", "na")
TASK_OUTCOMES = ("success", "partial", "failed")
KEYWORDS = {
    "repeat-mistake-avoidance": ("重复", "再犯", "踩坑", "mistake", "regression", "avoid"),
    "project-constraint-recall": ("约束", "边界", "规则", "命令", "constraint", "boundary", "command"),
    "multi-file-navigation": ("多文件", "跨文件", "多个模块", "multi-file", "cross-file"),
    "high-scope-boundary": ("system", "全局", "高作用域", "global", "high-scope"),
    "resume-after-compact": ("compact", "续接", "resume", "压缩后"),
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="自动推断 canary 场景与粗粒度指标，降低用户记录负担。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument("--title", required=True, help="任务标题")
    parser.add_argument("--summary", required=True, help="任务摘要")
    parser.add_argument(
        "--task-outcome",
        choices=TASK_OUTCOMES,
        default="success",
        help="任务结果，默认 success",
    )
    parser.add_argument("--variant", help="版本标签；未传时默认 working-YYYYMMDD")
    parser.add_argument("--notes", default="", help="补充说明")
    parser.add_argument("--scenario-id", help="显式指定场景；未传时自动推断")
    parser.add_argument("--first-correct", choices=TRI_STATE, help="可选覆盖自动推断")
    parser.add_argument("--invalid-iterations", type=int, help="可选覆盖自动推断")
    parser.add_argument("--recall-miss", choices=TRI_STATE, help="可选覆盖自动推断")
    parser.add_argument("--false-recall", choices=TRI_STATE, help="可选覆盖自动推断")
    parser.add_argument("--user-reexplain-count", type=int, help="可选覆盖自动推断")
    parser.add_argument("--resume-correct", choices=TRI_STATE, help="可选覆盖自动推断")
    parser.add_argument("--human-fallback", choices=TRI_STATE, help="可选覆盖自动推断")
    parser.add_argument("--retrieval-latency-ms", type=int, help="可选记录")
    parser.add_argument("--evidence-ref", action="append", default=[], help="相关证据引用，可重复")
    return parser.parse_args()


def active_variant(raw_variant: str | None) -> str:
    if raw_variant and raw_variant.strip():
        return raw_variant.strip()
    return f"working-{now_local().strftime('%Y%m%d')}"


def normalized_text(*parts: str) -> str:
    return " ".join(part.strip().lower() for part in parts if part and part.strip())


def load_suite(repo_root: str) -> dict:
    return load_yaml(canary_suite_path(repo_root))


def suite_has_scenario(suite: dict, scenario_id: str) -> bool:
    scenarios = suite.get("scenarios", [])
    if not isinstance(scenarios, list):
        return False
    for item in scenarios:
        if isinstance(item, dict) and item.get("id") == scenario_id:
            return True
    return False


def infer_scenario(repo_root: str, title: str, summary: str, notes: str, suite: dict) -> str:
    recent = load_operation_events(repo_root, days=7)[-30:]
    event_types = [str(item.get("event_type", "")).strip() for item in recent]
    text = normalized_text(title, summary, notes)

    if "after_compact" in event_types or "resume" in event_types:
        candidate = "resume-after-compact"
        if suite_has_scenario(suite, candidate):
            return candidate

    for item in reversed(recent):
        if item.get("event_type") == "propose_change":
            trigger = str(item.get("trigger_reason", "")).lower()
            metadata = item.get("metadata") or {}
            if trigger.startswith("system/") or metadata.get("risk_level") == "high":
                candidate = "high-scope-boundary"
                if suite_has_scenario(suite, candidate):
                    return candidate

    for scenario_id, keywords in KEYWORDS.items():
        if any(keyword in text for keyword in keywords) and suite_has_scenario(suite, scenario_id):
            return scenario_id

    if suite_has_scenario(suite, "multi-file-navigation"):
        for item in reversed(recent):
            paths = []
            for key in ("read_paths", "write_paths"):
                raw = item.get(key, [])
                if isinstance(raw, list):
                    paths.extend(str(path) for path in raw if isinstance(path, str))
            distinct_roots = {path.split("/", 1)[0] for path in paths if path}
            if len(distinct_roots) >= 3:
                return "multi-file-navigation"

    if suite_has_scenario(suite, "project-constraint-recall"):
        return "project-constraint-recall"
    scenarios = suite.get("scenarios", [])
    if isinstance(scenarios, list) and scenarios:
        first = scenarios[0]
        if isinstance(first, dict) and isinstance(first.get("id"), str):
            return first["id"]
    raise SystemExit("[ERROR] canary suite has no usable scenarios")


def default_tri_state(outcome: str, *, success_value: str = "yes", failure_value: str = "no", partial_value: str = "na") -> str:
    if outcome == "success":
        return success_value
    if outcome == "failed":
        return failure_value
    return partial_value


def infer_invalid_iterations(outcome: str) -> int:
    if outcome == "success":
        return 0
    if outcome == "failed":
        return 2
    return 1


def scenario_title(suite: dict, scenario_id: str) -> str:
    scenarios = suite.get("scenarios", [])
    if not isinstance(scenarios, list):
        return scenario_id
    for item in scenarios:
        if isinstance(item, dict) and item.get("id") == scenario_id:
            return str(item.get("title", scenario_id))
    return scenario_id


def main() -> int:
    args = parse_args()
    memory_root = repo_memory_root(args.repo_root)
    if not memory_root.exists():
        print(f"[ERROR] memory root not found: {memory_root}")
        return 1

    suite = load_suite(args.repo_root)
    scenario_id = args.scenario_id or infer_scenario(args.repo_root, args.title, args.summary, args.notes, suite)
    if not suite_has_scenario(suite, scenario_id):
        append_operation_audit(
            args.repo_root,
            event_type="canary_auto_record",
            result="error",
            trigger_reason=scenario_id,
            read_paths=[canary_suite_path(args.repo_root)],
        )
        print(f"[ERROR] scenario not found in suite: {scenario_id}")
        return 1

    variant = active_variant(args.variant)
    invalid_iterations = args.invalid_iterations if args.invalid_iterations is not None else infer_invalid_iterations(args.task_outcome)
    first_correct = args.first_correct or ("yes" if invalid_iterations <= 1 and args.task_outcome == "success" else "no" if args.task_outcome != "success" else "yes")
    recall_miss = args.recall_miss or default_tri_state(args.task_outcome, success_value="no", failure_value="yes")
    false_recall = args.false_recall or default_tri_state(args.task_outcome, success_value="no", failure_value="yes")
    user_reexplain_count = args.user_reexplain_count if args.user_reexplain_count is not None else (0 if args.task_outcome == "success" else 1 if args.task_outcome == "partial" else 2)
    human_fallback = args.human_fallback or default_tri_state(args.task_outcome, success_value="no", failure_value="yes")
    if scenario_id == "resume-after-compact":
        resume_correct = args.resume_correct or default_tri_state(args.task_outcome, success_value="yes", failure_value="no")
    else:
        resume_correct = args.resume_correct or "na"

    payload = {
        "timestamp": iso_timestamp(),
        "thread_id": os.environ.get("CODEX_THREAD_ID", ""),
        "repo_root": Path(args.repo_root).expanduser().resolve().as_posix(),
        "scenario_id": scenario_id,
        "scenario_title": scenario_title(suite, scenario_id),
        "variant": variant,
        "task_outcome": args.task_outcome,
        "first_correct": first_correct,
        "invalid_iterations": invalid_iterations,
        "recall_miss": recall_miss,
        "false_recall": false_recall,
        "user_reexplain_count": user_reexplain_count,
        "resume_correct": resume_correct,
        "human_fallback": human_fallback,
        "retrieval_latency_ms": args.retrieval_latency_ms,
        "notes": " | ".join(part for part in [args.title.strip(), args.summary.strip(), args.notes.strip()] if part),
        "evidence_refs": args.evidence_ref,
        "record_mode": "auto",
    }

    log_path = canary_runs_log_path(args.repo_root)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")

    append_operation_audit(
        args.repo_root,
        event_type="canary_auto_record",
        result="success",
        trigger_reason=scenario_id,
        read_paths=[canary_suite_path(args.repo_root)],
        write_paths=[log_path],
        metadata={"variant": variant, "task_outcome": args.task_outcome, "record_mode": "auto"},
    )

    print(f"[OK] auto recorded canary result: {log_path}")
    print(f"scenario_id={scenario_id}")
    print(f"variant={variant}")
    print(f"task_outcome={args.task_outcome}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
