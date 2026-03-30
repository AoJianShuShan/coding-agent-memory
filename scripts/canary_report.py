#!/usr/bin/env python3

from __future__ import annotations

import argparse
from collections import defaultdict

from memory_common import (
    append_operation_audit,
    canary_suite_path,
    load_canary_results,
    load_yaml,
    overwrite,
    repo_memory_root,
    timestamp_slug,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="汇总 canary 任务结果，比较 skill 版本前后是否真的变好。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument("--days", type=int, default=90, help="统计最近多少天的 canary 结果，默认 90")
    parser.add_argument("--variant", action="append", default=[], help="只看指定 variant，可重复")
    parser.add_argument("--baseline", help="基线 variant，用于比较")
    parser.add_argument("--candidate", help="候选 variant，用于比较")
    parser.add_argument("--write-report", action="store_true", help="把报告写入 scratch/canary-report-*.md")
    return parser.parse_args()


def latest_results_by_variant(results: list[dict], variants: list[str]) -> dict[str, dict[str, dict]]:
    selected = set(variants)
    grouped: dict[str, dict[str, dict]] = defaultdict(dict)
    for item in results:
        variant = str(item.get("variant", "")).strip()
        scenario_id = str(item.get("scenario_id", "")).strip()
        timestamp = str(item.get("timestamp", "")).strip()
        if not variant or not scenario_id:
            continue
        if selected and variant not in selected:
            continue
        previous = grouped[variant].get(scenario_id)
        if previous is None or str(previous.get("timestamp", "")) < timestamp:
            grouped[variant][scenario_id] = item
    return grouped


def bool_metric_value(value: str) -> float | None:
    lowered = value.strip().lower()
    if lowered == "yes":
        return 1.0
    if lowered == "no":
        return 0.0
    return None


def pct_text(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.1f}%"


def avg_text(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.2f}"


def summarize_variant(records_by_scenario: dict[str, dict], total_scenarios: int) -> dict:
    records = list(records_by_scenario.values())
    covered = len(records)
    success = sum(1 for item in records if item.get("task_outcome") == "success")
    partial = sum(1 for item in records if item.get("task_outcome") == "partial")
    failed = sum(1 for item in records if item.get("task_outcome") == "failed")

    def avg_numeric(field: str) -> float | None:
        values = []
        for item in records:
            raw = item.get(field)
            if isinstance(raw, (int, float)):
                values.append(float(raw))
        if not values:
            return None
        return sum(values) / len(values)

    def avg_bool(field: str) -> float | None:
        values = []
        for item in records:
            raw = item.get(field)
            if isinstance(raw, str):
                value = bool_metric_value(raw)
                if value is not None:
                    values.append(value)
        if not values:
            return None
        return sum(values) / len(values)

    timestamps = [str(item.get("timestamp", "")).strip() for item in records if str(item.get("timestamp", "")).strip()]
    return {
        "covered": covered,
        "total_scenarios": total_scenarios,
        "success": success,
        "partial": partial,
        "failed": failed,
        "task_success_rate": (success / covered) if covered else None,
        "first_correct_rate": avg_bool("first_correct"),
        "recall_miss_rate": avg_bool("recall_miss"),
        "false_recall_rate": avg_bool("false_recall"),
        "resume_correct_rate": avg_bool("resume_correct"),
        "human_fallback_rate": avg_bool("human_fallback"),
        "avg_invalid_iterations": avg_numeric("invalid_iterations"),
        "avg_user_reexplain_count": avg_numeric("user_reexplain_count"),
        "avg_retrieval_latency_ms": avg_numeric("retrieval_latency_ms"),
        "last_run_at": max(timestamps) if timestamps else "无",
    }


def metric_delta_line(label: str, baseline: float | None, candidate: float | None, *, higher_is_better: bool, percent: bool = False) -> str:
    if baseline is None or candidate is None:
        return f"- {label}: n/a"
    delta = candidate - baseline
    if percent:
        baseline_text = pct_text(baseline)
        candidate_text = pct_text(candidate)
        delta_text = f"{delta * 100:+.1f}pp"
    else:
        baseline_text = avg_text(baseline)
        candidate_text = avg_text(candidate)
        delta_text = f"{delta:+.2f}"
    improved = delta > 0 if higher_is_better else delta < 0
    status = "improved" if improved else "regressed" if delta != 0 else "unchanged"
    return f"- {label}: {baseline_text} -> {candidate_text} ({delta_text}, {status})"


def comparison_verdict(baseline: dict, candidate: dict) -> str:
    checks = [
        (candidate.get("task_success_rate"), baseline.get("task_success_rate"), True),
        (candidate.get("first_correct_rate"), baseline.get("first_correct_rate"), True),
        (candidate.get("avg_invalid_iterations"), baseline.get("avg_invalid_iterations"), False),
        (candidate.get("recall_miss_rate"), baseline.get("recall_miss_rate"), False),
        (candidate.get("false_recall_rate"), baseline.get("false_recall_rate"), False),
        (candidate.get("avg_user_reexplain_count"), baseline.get("avg_user_reexplain_count"), False),
    ]
    improved = 0
    regressed = 0
    for cand, base, higher_is_better in checks:
        if cand is None or base is None:
            continue
        if cand == base:
            continue
        if (cand > base and higher_is_better) or (cand < base and not higher_is_better):
            improved += 1
        else:
            regressed += 1
    if improved > regressed:
        return "候选版本整体更好，但仍应检查场景覆盖是否一致。"
    if regressed > improved:
        return "候选版本出现退化信号，不建议只凭局部手感上线。"
    return "当前结果不够明显，建议补更多场景或补齐缺失记录。"


def scenario_status(item: dict | None) -> str:
    if item is None:
        return "missing"
    return (
        f"{item.get('task_outcome', 'unknown')}, "
        f"first_correct={item.get('first_correct', 'na')}, "
        f"recall_miss={item.get('recall_miss', 'na')}, "
        f"false_recall={item.get('false_recall', 'na')}, "
        f"invalid_iterations={item.get('invalid_iterations', 'n/a')}"
    )


def main() -> int:
    args = parse_args()
    memory_root = repo_memory_root(args.repo_root)
    if not memory_root.exists():
        print(f"[ERROR] memory root not found: {memory_root}")
        return 1

    suite_path = canary_suite_path(args.repo_root)
    suite = load_yaml(suite_path)
    scenarios = suite.get("scenarios", [])
    if not isinstance(scenarios, list) or not scenarios:
        print(f"[ERROR] canary suite missing or invalid: {suite_path}")
        return 1

    if bool(args.baseline) ^ bool(args.candidate):
        print("[ERROR] baseline 与 candidate 必须一起传，或都不传。")
        return 1

    results = load_canary_results(args.repo_root, days=args.days)
    variants = list(args.variant)
    if args.baseline and args.baseline not in variants:
        variants.append(args.baseline)
    if args.candidate and args.candidate not in variants:
        variants.append(args.candidate)

    latest = latest_results_by_variant(results, variants)
    if not latest:
        report = "# Canary Report\n\n- 近窗口内没有 canary 结果。\n"
        print(report.rstrip())
        write_paths = []
        if args.write_report:
            report_path = memory_root / "scratch" / f"canary-report-{timestamp_slug()}.md"
            overwrite(report_path, report)
            print(f"[OK] wrote report: {report_path}")
            write_paths.append(report_path)
        append_operation_audit(
            args.repo_root,
            event_type="canary_report",
            result="success",
            trigger_reason="canary-summary-no-results",
            read_paths=[suite_path, memory_root / "evidence" / "logs"],
            write_paths=write_paths,
            metadata={"days": args.days, "result_count": 0},
        )
        return 0

    all_variants = sorted(latest.keys())
    summaries = {variant: summarize_variant(records, len(scenarios)) for variant, records in latest.items()}

    lines = [
        "# Canary Report",
        "",
        "## Scope",
        "- 这是任务级 canary 评测报告，用来比较 skill 版本前后是否真的变好。",
        f"- suite_file: {suite_path}",
        f"- window_days: {args.days}",
        "",
        "## Variants",
        *(f"- {variant}" for variant in all_variants),
        "",
    ]

    for variant in all_variants:
        summary = summaries[variant]
        missing = [item.get("id") for item in scenarios if item.get("id") not in latest[variant]]
        lines.extend(
            [
                f"## Variant: {variant}",
                f"- covered_scenarios: {summary['covered']}/{summary['total_scenarios']}",
                f"- outcomes: success={summary['success']}, partial={summary['partial']}, failed={summary['failed']}",
                f"- task_success_rate: {pct_text(summary['task_success_rate'])}",
                f"- first_correct_rate: {pct_text(summary['first_correct_rate'])}",
                f"- recall_miss_rate: {pct_text(summary['recall_miss_rate'])}",
                f"- false_recall_rate: {pct_text(summary['false_recall_rate'])}",
                f"- resume_correct_rate: {pct_text(summary['resume_correct_rate'])}",
                f"- human_fallback_rate: {pct_text(summary['human_fallback_rate'])}",
                f"- avg_invalid_iterations: {avg_text(summary['avg_invalid_iterations'])}",
                f"- avg_user_reexplain_count: {avg_text(summary['avg_user_reexplain_count'])}",
                f"- avg_retrieval_latency_ms: {avg_text(summary['avg_retrieval_latency_ms'])}",
                f"- last_run_at: {summary['last_run_at']}",
                "- missing_scenarios: " + (", ".join(missing) if missing else "无"),
                "",
            ]
        )

    lines.extend(["## Scenario Matrix"])
    for scenario in scenarios:
        scenario_id = scenario.get("id", "")
        lines.extend(
            [
                f"- {scenario_id}: {scenario.get('title', scenario_id)}",
                *(f"  {variant}: {scenario_status(latest[variant].get(scenario_id))}" for variant in all_variants),
            ]
        )
    lines.append("")

    if args.baseline and args.candidate and args.baseline in summaries and args.candidate in summaries:
        baseline = summaries[args.baseline]
        candidate = summaries[args.candidate]
        lines.extend(
            [
                f"## Comparison: {args.baseline} -> {args.candidate}",
                metric_delta_line("task_success_rate", baseline["task_success_rate"], candidate["task_success_rate"], higher_is_better=True, percent=True),
                metric_delta_line("first_correct_rate", baseline["first_correct_rate"], candidate["first_correct_rate"], higher_is_better=True, percent=True),
                metric_delta_line("recall_miss_rate", baseline["recall_miss_rate"], candidate["recall_miss_rate"], higher_is_better=False, percent=True),
                metric_delta_line("false_recall_rate", baseline["false_recall_rate"], candidate["false_recall_rate"], higher_is_better=False, percent=True),
                metric_delta_line("resume_correct_rate", baseline["resume_correct_rate"], candidate["resume_correct_rate"], higher_is_better=True, percent=True),
                metric_delta_line("human_fallback_rate", baseline["human_fallback_rate"], candidate["human_fallback_rate"], higher_is_better=False, percent=True),
                metric_delta_line("avg_invalid_iterations", baseline["avg_invalid_iterations"], candidate["avg_invalid_iterations"], higher_is_better=False),
                metric_delta_line("avg_user_reexplain_count", baseline["avg_user_reexplain_count"], candidate["avg_user_reexplain_count"], higher_is_better=False),
                metric_delta_line("avg_retrieval_latency_ms", baseline["avg_retrieval_latency_ms"], candidate["avg_retrieval_latency_ms"], higher_is_better=False),
                "",
                "## Verdict",
                f"- {comparison_verdict(baseline, candidate)}",
                "",
            ]
        )

    lines.extend(
        [
            "## Next Step",
            "- coverage 不足时，先补齐缺失场景，再谈前后版本优劣。",
            "- 任务级 canary 结果优先于单纯文件结构指标。",
            "- 如果结果接近，再结合 usage_report 与 evaluate_memory 看系统是否变脏。",
            "",
        ]
    )

    report = "\n".join(lines)
    print(report)
    write_paths = []
    if args.write_report:
        report_path = memory_root / "scratch" / f"canary-report-{timestamp_slug()}.md"
        overwrite(report_path, report + "\n")
        print(f"[OK] wrote report: {report_path}")
        write_paths.append(report_path)

    append_operation_audit(
        args.repo_root,
        event_type="canary_report",
        result="success",
        trigger_reason="canary-summary",
        read_paths=[suite_path, memory_root / "evidence" / "logs"],
        write_paths=write_paths,
        metadata={
            "days": args.days,
            "variants": all_variants,
            "baseline": args.baseline,
            "candidate": args.candidate,
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
