"""Show campaign progress from send_log.csv and sent_progress.json."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path


def load_total(csv_path: Path) -> int:
    with csv_path.open(newline="", encoding="utf-8-sig") as f:
        return sum(1 for _ in csv.DictReader(f))


def load_sent(progress_file: Path) -> set[str]:
    if not progress_file.is_file():
        return set()
    data = json.loads(progress_file.read_text(encoding="utf-8"))
    return {e.lower() for e in data.get("sent", [])}


def load_log(log_file: Path) -> list[dict[str, str]]:
    if not log_file.is_file():
        return []
    with log_file.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def bar(current: int, total: int, width: int = 40) -> str:
    if total <= 0:
        return "[" + "-" * width + "] 0%"
    filled = int(width * current / total)
    pct = 100 * current / total
    return f"[{'#' * filled}{'-' * (width - filled)}] {current}/{total} ({pct:.1f}%)"


def main() -> int:
    parser = argparse.ArgumentParser(description="Show HR email campaign status.")
    parser.add_argument("--csv", default="Collated_emails - Sheet1.csv")
    parser.add_argument("--progress-file", default="sent_progress.json")
    parser.add_argument("--log-file", default="send_log.csv")
    parser.add_argument("--last", type=int, default=10, help="Show last N log rows")
    args = parser.parse_args()

    csv_path = Path(args.csv)
    progress_file = Path(args.progress_file)
    log_file = Path(args.log_file)

    total = load_total(csv_path) if csv_path.is_file() else 0
    sent = load_sent(progress_file)
    logs = load_log(log_file)

    success = sum(1 for row in logs if row.get("status") == "success")
    failed = sum(1 for row in logs if row.get("status") == "failed")
    pending = max(total - len(sent), 0)

    print("HR Email Campaign Status")
    print("=" * 50)
    print(f"Total contacts : {total}")
    print(f"Successfully sent: {len(sent)}")
    print(f"Pending          : {pending}")
    print(f"Log successes    : {success}")
    print(f"Log failures     : {failed}")
    print()
    print("Overall progress:")
    print(bar(len(sent), total))

    if logs:
        templates = Counter(row.get("template_id", "?") for row in logs if row.get("status") == "success")
        if templates:
            print("\nTemplates used (success):")
            for tid, count in templates.most_common():
                print(f"  {tid}: {count}")

        print(f"\nLast {min(args.last, len(logs))} sends:")
        for row in logs[-args.last :]:
            mark = "OK" if row.get("status") == "success" else "FAIL"
            print(
                f"  [{mark}] {row.get('sent_at', '')} | "
                f"{row.get('email', '')} | {row.get('company', '')} | "
                f"{row.get('template_id', '')}"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
