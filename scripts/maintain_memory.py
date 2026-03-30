#!/usr/bin/env python3

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from memory_common import LEGACY_SYSTEM_FILES, LONG_TERM_DIRS, append_operation_audit, load_frontmatter, overwrite, repo_memory_root, timestamp_slug


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="生成 .agent-memory 维护报告，不直接改写内容。")
    parser.add_argument("--repo-root", required=True, help="项目根目录")
    parser.add_argument(
        "--write-report",
        action="store_true",
        help="把报告写入 scratch/maintenance-report-*.md",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    memory_root = repo_memory_root(args.repo_root)
    if not memory_root.exists():
        print(f"[ERROR] memory root not found: {memory_root}")
        return 1

    counts = Counter()
    statuses = Counter()
    duplicate_map: dict[str, list[str]] = defaultdict(list)
    thick_system: list[str] = []

    for relative_dir in LONG_TERM_DIRS:
        target = memory_root / relative_dir
        if not target.exists():
            continue
        for path in sorted(target.rglob("*.md")):
            relative_path = path.relative_to(memory_root).as_posix()
            if relative_path in LEGACY_SYSTEM_FILES:
                continue
            counts[relative_dir] += 1
            duplicate_map[path.stem].append(relative_path)
            data, _ = load_frontmatter(path)
            status = data.get("status")
            if isinstance(status, str) and status:
                statuses[status] += 1
            if relative_dir == "system":
                line_count = len(path.read_text(encoding="utf-8").splitlines())
                if line_count > 120:
                    thick_system.append(f"{relative_path} ({line_count} lines)")

    duplicates = {
        stem: paths for stem, paths in duplicate_map.items() if len(paths) > 1 and stem != ".gitkeep"
    }
    queue_count = len(list((memory_root / "review-queue").glob("*.md")))
    report = "\n".join(
        [
            "# Maintenance Report",
            "",
            "## Counts",
            *(f"- {name}: {counts.get(name, 0)}" for name in LONG_TERM_DIRS),
            f"- review-queue: {queue_count}",
            "",
            "## Status Distribution",
            *(f"- {name}: {value}" for name, value in sorted(statuses.items())),
            "" if statuses else "- 无",
            "",
            "## Thick System Files",
            *(f"- {item}" for item in thick_system),
            "" if thick_system else "- 无",
            "",
            "## Duplicate Stems",
            *(f"- {stem}: {', '.join(paths)}" for stem, paths in sorted(duplicates.items())),
            "" if duplicates else "- 无",
            "",
            "## Next Actions",
            "- 优先处理厚的 `system/` 文件。",
            "- 检查重复 stem 是否意味着职责冲突。",
            "- 汇总 `review-queue/`，但不要把提案直接当真相层。",
            "",
        ]
    )

    print(report)
    write_paths: list[Path] = []
    if args.write_report:
        report_path = memory_root / "scratch" / f"maintenance-report-{timestamp_slug()}.md"
        overwrite(report_path, report + "\n")
        print(f"[OK] wrote report: {report_path}")
        write_paths.append(report_path)
    append_operation_audit(
        args.repo_root,
        event_type="maintain",
        result="success",
        trigger_reason="maintenance-scan",
        read_paths=[*LONG_TERM_DIRS, "review-queue"],
        write_paths=write_paths,
        metadata={"review_queue_backlog": queue_count, "thick_system_files": len(thick_system)},
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
