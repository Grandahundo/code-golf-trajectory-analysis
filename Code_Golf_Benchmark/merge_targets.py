#!/usr/bin/env python3
"""
Merge target character counts from benchmark selection Excel into the JSONL dataset.

Reads ``benchmark_1_3_2_selection.xlsx`` (sheet: 选定100题) and merges three
target levels into every record in ``code_golf_selected.jsonl``:

  target_hard   ← 最优解(Best)      — 人类最优
  target_medium ← 25%分位数(Q25)     — 上四分位
  target_easy   ← 50%分位数(Q50/中位数) — 中位数

Run once. Idempotent — running again just refreshes the values.

Usage:
    python merge_targets.py                 # merge all
    python merge_targets.py --dry-run       # preview without writing
"""

import argparse
import json
import sys
from pathlib import Path

import openpyxl


SCRIPT_DIR = Path(__file__).resolve().parent
START_TEST = SCRIPT_DIR / "Start_test"
EXCEL_FILE = START_TEST / "benchmark_1_3_2_selection.xlsx"
JSONL_FILE = START_TEST / "code_golf_selected.jsonl"

# Column indices (0-based) in the "选定100题" sheet:
#   B=题号(1), I=最优解(8), J=Q25(9), K=Q50(10)
COL_TASK_ID = 1
COL_BEST = 8   # → target_hard
COL_Q25 = 9    # → target_medium
COL_Q50 = 10   # → target_easy


def load_targets_from_excel(excel_path: Path) -> dict:
    """Return {task_id: {target_easy, target_medium, target_hard}} from Excel."""
    wb = openpyxl.load_workbook(excel_path, data_only=True)
    ws = wb["选定100题"]

    targets = {}
    for row in ws.iter_rows(min_row=3, max_row=ws.max_row, values_only=True):
        tid = row[COL_TASK_ID]
        if tid is None or not isinstance(tid, (int, float)):
            continue
        best = row[COL_BEST]
        q25 = row[COL_Q25]
        q50 = row[COL_Q50]
        targets[int(tid)] = {
            "target_hard": int(best) if best is not None else 0,
            "target_medium": int(q25) if q25 is not None else 0,
            "target_easy": int(q50) if q50 is not None else 0,
        }
    wb.close()
    return targets


def merge(jsonl_path: Path, targets: dict, dry_run: bool = False) -> list:
    """Merge targets into JSONL records. Returns the updated records list."""
    if not jsonl_path.exists():
        print(f"[ERROR] Dataset not found: {jsonl_path}")
        sys.exit(1)

    records = []
    updated = 0
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            tid = r["task_id"]
            if tid in targets:
                r.update(targets[tid])
                updated += 1
            else:
                r.setdefault("target_hard", 0)
                r.setdefault("target_medium", 0)
                r.setdefault("target_easy", 0)
            records.append(r)

    if not dry_run:
        with open(jsonl_path, "w", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Merged targets for {updated}/{len(records)} tasks.")
    return records


def preview(records: list, n: int = 5) -> None:
    """Print a preview of the merged data."""
    print(f"\n{'─' * 70}")
    print(f"{'task_id':>8}  {'difficulty':>8}  {'easy(Q50)':>10}  {'medium(Q25)':>12}  {'hard(Best)':>12}")
    print(f"{'─' * 70}")
    for r in records[:n]:
        print(
            f"{r['task_id']:>8}  {r.get('difficulty', ''):>8}  "
            f"{r.get('target_easy', 0):>10}  {r.get('target_medium', 0):>12}  "
            f"{r.get('target_hard', 0):>12}"
        )
    if len(records) > n:
        print(f"  ... and {len(records) - n} more")
    print(f"{'─' * 70}")


def main():
    parser = argparse.ArgumentParser(description="Merge target char counts into JSONL")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing")
    args = parser.parse_args()

    if not EXCEL_FILE.exists():
        print(f"[ERROR] Excel file not found: {EXCEL_FILE}")
        sys.exit(1)

    targets = load_targets_from_excel(EXCEL_FILE)
    print(f"Loaded targets for {len(targets)} tasks from Excel.")

    records = merge(JSONL_FILE, targets, dry_run=args.dry_run)

    if args.dry_run:
        print("[Dry run — JSONL not modified]")
    else:
        print(f"Written to: {JSONL_FILE}")

    preview(records, n=5)


if __name__ == "__main__":
    main()
