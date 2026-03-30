#!/usr/bin/env python3

from __future__ import annotations

import argparse
from pathlib import Path

from memory_common import append_operation_audit, iso_timestamp, overwrite, repo_memory_root
PLACEHOLDERS = {"待补充。", "无。", "checkpoint", "pre-compact", "handoff"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="刷新 scratch/active-handoff.md，减少 auto compact 后的运行态损失。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument(
        "--mode",
        choices=("checkpoint", "pre-compact", "handoff"),
        default="checkpoint",
        help="本次 checkpoint 的类型",
    )
    parser.add_argument("--goal", help="当前目标")
    parser.add_argument("--next-step", help="下一步动作")
    parser.add_argument("--completed", action="append", help="已完成事项，可重复传入")
    parser.add_argument("--blocker", action="append", help="当前 blocker，可重复传入")
    parser.add_argument("--evidence", action="append", help="相关 evidence 路径，可重复传入")
    parser.add_argument("--plan-step", action="append", help="当前计划步骤，提供时会重写 current-plan")
    parser.add_argument("--note", action="append", help="追加到 working-notes 的临时记录")
    parser.add_argument(
        "--clear-section",
        action="append",
        choices=("goal", "completed", "next-step", "blockers", "evidence"),
        default=[],
        help="显式清空某个 handoff section",
    )
    parser.add_argument(
        "--clear-plan",
        action="store_true",
        help="清空 current-plan 并写回占位内容",
    )
    return parser.parse_args()


def normalize_items(values: list[str] | None) -> list[str]:
    if values is None:
        return []
    return [value.strip() for value in values if value and value.strip()]


def parse_sections(path: Path) -> dict[str, list[str]]:
    if not path.exists():
        return {}
    current: str | None = None
    parsed: dict[str, list[str]] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            current = line[3:].strip()
            parsed[current] = []
            continue
        if not current or not line:
            continue
        if line.startswith("- "):
            item = line[2:].strip()
        elif line[0].isdigit() and ". " in line:
            item = line.split(". ", 1)[1].strip()
        else:
            item = line
        if item and item not in PLACEHOLDERS:
            parsed.setdefault(current, []).append(item)
    return parsed


def first_or_empty(values: list[str]) -> list[str]:
    return values[:1] if values else []


def bullet_lines(items: list[str], placeholder: str) -> list[str]:
    if items:
        return [f"- {item}" for item in items]
    return [f"- {placeholder}"]


def render_active_handoff(state: dict[str, list[str]], mode: str) -> str:
    return "\n".join(
        [
            "# Active Handoff",
            "",
            "## Checkpoint Time",
            f"- {iso_timestamp()}",
            "",
            "## Checkpoint Type",
            f"- {mode}",
            "",
            "## Current Goal",
            *bullet_lines(state["goal"], "待补充。"),
            "",
            "## Completed",
            *bullet_lines(state["completed"], "待补充。"),
            "",
            "## Next Step",
            *bullet_lines(state["next_step"], "待补充。"),
            "",
            "## Blockers",
            *bullet_lines(state["blockers"], "无。"),
            "",
            "## Evidence",
            *bullet_lines(state["evidence"], "待补充。"),
            "",
            "## Resume Order",
            "1. 先读本文件。",
            "2. 再读 `scratch/current-plan.md`。",
            "3. 再看 `git status -sb` 与 `git diff --stat`。",
            "4. 最后打开上面引用的 evidence。",
            "",
        ]
    )


def render_current_plan(steps: list[str]) -> str:
    rendered_steps = [f"- {step}" for step in steps] if steps else ["- 待补充。"]
    return "\n".join(
        [
            "# Current Plan",
            "",
            "## Steps",
            *rendered_steps,
            "",
        ]
    )


def append_working_notes(path: Path, notes: list[str]) -> None:
    if not notes:
        return
    timestamp = iso_timestamp()
    existing = path.read_text(encoding="utf-8") if path.exists() else "# Working Notes\n\n## Notes\n- 待补充。\n"
    existing_lines = existing.splitlines()
    filtered_lines = [line for line in existing_lines if line.strip() != "- 待补充。"]
    if "## Notes" not in filtered_lines:
        filtered_lines.extend(["", "## Notes"])
    if filtered_lines and filtered_lines[-1] != "":
        filtered_lines.append("")
    filtered_lines.extend(f"- {timestamp} {note}" for note in notes)
    filtered_lines.append("")
    overwrite(path, "\n".join(filtered_lines))


def main() -> int:
    args = parse_args()
    memory_root = repo_memory_root(args.repo_root)
    if not memory_root.exists():
        print(f"[ERROR] memory root not found: {memory_root}")
        return 1

    active_handoff_path = memory_root / "scratch" / "active-handoff.md"
    current_plan_path = memory_root / "scratch" / "current-plan.md"
    working_notes_path = memory_root / "scratch" / "working-notes.md"

    sections = parse_sections(active_handoff_path)
    state = {
        "goal": first_or_empty(sections.get("Current Goal", [])),
        "completed": sections.get("Completed", []),
        "next_step": first_or_empty(sections.get("Next Step", [])),
        "blockers": sections.get("Blockers", []),
        "evidence": sections.get("Evidence", []),
    }

    if "goal" in args.clear_section:
        state["goal"] = []
    if "next-step" in args.clear_section:
        state["next_step"] = []
    if "completed" in args.clear_section:
        state["completed"] = []
    if "blockers" in args.clear_section:
        state["blockers"] = []
    if "evidence" in args.clear_section:
        state["evidence"] = []

    if args.goal is not None:
        state["goal"] = [args.goal.strip()] if args.goal.strip() else []
    if args.next_step is not None:
        state["next_step"] = [args.next_step.strip()] if args.next_step.strip() else []
    if args.completed is not None:
        state["completed"] = normalize_items(args.completed)
    if args.blocker is not None:
        state["blockers"] = normalize_items(args.blocker)
    if args.evidence is not None:
        state["evidence"] = normalize_items(args.evidence)

    overwrite(active_handoff_path, render_active_handoff(state, args.mode))

    if args.clear_plan or args.plan_step is not None:
        overwrite(current_plan_path, render_current_plan(normalize_items(args.plan_step)))

    append_working_notes(working_notes_path, normalize_items(args.note))

    write_paths: list[Path] = [active_handoff_path]
    if args.clear_plan or args.plan_step is not None:
        write_paths.append(current_plan_path)
    if args.note:
        write_paths.append(working_notes_path)

    append_operation_audit(
        args.repo_root,
        event_type="checkpoint",
        result="success",
        trigger_reason=args.mode,
        read_paths=[active_handoff_path],
        write_paths=write_paths,
        metadata={
            "mode": args.mode,
            "plan_updated": args.clear_plan or args.plan_step is not None,
            "notes_added": len(normalize_items(args.note)),
        },
    )

    print(f"[OK] updated checkpoint: {active_handoff_path}")
    if args.clear_plan or args.plan_step is not None:
        print(f"[OK] updated plan: {current_plan_path}")
    if args.note:
        print(f"[OK] appended notes: {working_notes_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
