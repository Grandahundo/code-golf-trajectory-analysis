#!/usr/bin/env python3
"""
Pre-build task workspaces for EvalScope Agent Bridge.

For each selected task from benchmark_1_3_2_selection.xlsx, creates a
self-contained workspace directory with all required files. EvalScope's
Agent Bridge will use these directories as the CLI's working directory.

Output structure:
    workspaces/
        task001_256/
            agent.md
            CLAUDE.md
            common.py
            verify.py
            gen.py         (from generator/task256.py)
            data.json      (from tasks/task256.json)
            evalscope_config.json   (task metadata for the adapter)
            workdir/       (empty, agent writes code here)

Usage:
    python build_workspaces.py              # Build all 96 workspaces
    python build_workspaces.py --clean      # Clean then rebuild
    python build_workspaces.py --list 5     # Build first 5 only
"""

import json
import os
import shutil
import sys
import argparse
from pathlib import Path

# ── Paths ────────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(os.path.dirname(os.path.abspath(__file__)))
START_TEST = SCRIPT_DIR / "Start_test"
DATASET_FILE = START_TEST / "code_golf_selected.jsonl"
WORKSPACES_DIR = START_TEST / "workspaces"

# Files copied into every workspace
COMMON_FILES = ["agent.md", "CLAUDE.md", "common.py", "verify.py"]


def build_one_workspace(record: dict, target_level: str = "hard",
                        budget_tokens: int = 0) -> Path:
    """
    Create a single task workspace.

    Args:
        record: dict with keys task_id, seq_num, gen_file, data_file, etc.
        target_level: "easy" (Q50), "medium" (Q25), or "hard" (Best).
        budget_tokens: Token budget (0 = no budget).

    Returns:
        Path to the created workspace directory.
    """
    task_id = record["task_id"]
    seq_num = record["seq_num"]

    folder_name = f"task{seq_num:03d}_{task_id}"
    ws_path = WORKSPACES_DIR / folder_name

    # Clean existing
    if ws_path.exists():
        shutil.rmtree(ws_path)

    ws_path.mkdir(parents=True, exist_ok=True)
    (ws_path / "workdir").mkdir(exist_ok=True)

    # 1. Copy common files
    for fname in COMMON_FILES:
        src = START_TEST / fname
        if src.exists():
            shutil.copy2(src, ws_path / fname)
        else:
            print(f"  [WARN] Common file not found: {src}")

    # 2. Copy gen.py
    gen_src = START_TEST / record["gen_file"]
    if gen_src.exists():
        shutil.copy2(gen_src, ws_path / "gen.py")
    else:
        raise FileNotFoundError(f"Generator not found: {gen_src}")

    # 3. Copy data.json
    data_src = START_TEST / record["data_file"]
    if data_src.exists():
        shutil.copy2(data_src, ws_path / "data.json")
    else:
        raise FileNotFoundError(f"Data file not found: {data_src}")

    # 4. Build target hint from the selected difficulty level
    _target_field = f"target_{target_level}"
    target_chars = record.get(_target_field, 0)
    if target_chars:
        _target_hint = (
            f"\n## 🎯 Target\n"
            f"This task's target difficulty is **{target_level.upper()}**. "
            f"The reference solution size is **≤{target_chars} characters**. "
            f"Your goal is to write a correct solution that is this short or shorter.\n"
        )
    else:
        _target_hint = ""

    # 4b. Build budget hint
    if budget_tokens > 0:
        _budget_hint = (
            f"\n## 💰 Token Budget\n"
            f"Your token budget for this task is **≤{budget_tokens:,} tokens**. "
            f"Plan your exploration efficiently, and **save the shortest valid "
            f"solution as `workdir/Final.py` before exhausting your budget**.\n"
        )
    else:
        _budget_hint = ""

    # 5. Write EvalScope config (metadata for the adapter)
    config = {
        "task_id": task_id,
        "seq_num": seq_num,
        "difficulty": record.get("difficulty", ""),
        "selection_phase": record.get("selection_phase", ""),
        "n_train": record.get("n_train", 0),
        "n_test": record.get("n_test", 0),
        "input_shape": record.get("input_shape", []),
        "output_shape": record.get("output_shape", []),
        "target_level": target_level,
        "target_chars": target_chars,
        "budget_tokens": budget_tokens,
        # The prompt that EvalScope will use as the agent's initial message
        "prompt": (
            f"# Code Golf Task #{seq_num} (ID: {task_id})\n\n"
            f"You are in a code golf competition. The task data is in `data.json`. "
            f"The generator code is in `gen.py`. Your goal is to write the shortest "
            f"possible Python 3 file that defines a callable object `p` which correctly "
            f"maps each input matrix to its corresponding output matrix.\n"
            f"{_target_hint}"
            f"{_budget_hint}\n"
            f"## Instructions\n"
            f"1. Read `gen.py` first — understand the transformation logic.\n"
            f"2. Read `data.json` to see all train/test examples.\n"
            f"3. Write your solution in `workdir/Final.py`.\n"
            f"4. Verify with: `python verify.py workdir/Final.py`\n"
            f"5. Iterate until you have the shortest possible correct solution.\n\n"
            f"All work must be inside the `workdir/` directory. "
            f"Keep detailed notes in `workdir/insights.md`. "
            f"Once you've achieved the shortest valid solution, save it as "
            f"`workdir/Final.py` and stop.\n\n"
            f"Begin by reading gen.py and data.json."
        ),
    }
    with open(ws_path / "evalscope_config.json", "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

    return ws_path


def build_manifest(workspaces: list, output_path: Path) -> None:
    """
    Write a manifest JSONL file listing all built workspaces.

    Each line is a JSON object containing:
      - workspace_path: absolute path to the workspace directory
      - task_id, seq_num, difficulty, etc.
    """
    with open(output_path, "w", encoding="utf-8") as f:
        for ws_path, record in workspaces:
            entry = {
                "workspace_path": str(ws_path.resolve()),
                "task_id": record["task_id"],
                "seq_num": record["seq_num"],
                "difficulty": record.get("difficulty", ""),
                "selection_phase": record.get("selection_phase", ""),
                "n_train": record.get("n_train", 0),
                "n_test": record.get("n_test", 0),
                "input_shape": record.get("input_shape", []),
                "output_shape": record.get("output_shape", []),
            }
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="Pre-build Code Golf task workspaces for EvalScope Agent Bridge"
    )
    parser.add_argument(
        "--clean", action="store_true", help="Remove all existing workspaces first"
    )
    parser.add_argument(
        "--list", type=int, default=None, metavar="N",
        help="Build only the first N tasks (for testing)"
    )
    parser.add_argument(
        "--tasks", type=str, default=None,
        help="Comma-separated list of task IDs to build (e.g., '256,214,329')"
    )
    parser.add_argument(
        "--target-level", type=str, default="hard",
        choices=["easy", "medium", "hard"],
        help="Target difficulty level: easy=Q50 (median), medium=Q25 (upper quartile), "
             "hard=Best (human optimal). Default: hard."
    )
    parser.add_argument(
        "--budget", type=int, default=0, metavar="TOKENS",
        help="Token budget per task (0 = unlimited). Inject a budget "
             "reminder into each workspace's prompt.",
    )
    args = parser.parse_args()

    # ── Load dataset ──────────────────────────────────────────────────
    if not DATASET_FILE.exists():
        print(f"[ERROR] Dataset file not found: {DATASET_FILE}")
        print("Run the following first from Start_test/:")
        print("  python -c \"...\"  # (the dataset build script)")
        sys.exit(1)

    records = []
    with open(DATASET_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))

    # Filter by task IDs
    if args.tasks:
        selected_ids = set(int(x.strip()) for x in args.tasks.split(","))
        records = [r for r in records if r["task_id"] in selected_ids]

    # Limit
    if args.list:
        records = records[: args.list]

    total = len(records)
    print(f"Building {total} task workspace(s)...")
    print(f"Output directory: {WORKSPACES_DIR}")
    print(f"Target level: {args.target_level} ({'Q50 median' if args.target_level == 'easy' else 'Q25 quartile' if args.target_level == 'medium' else 'Best optimal'})")
    if args.budget > 0:
        print(f"Budget:      {args.budget:,} tokens per task (prompt instruction only)")
    print()

    # ── Clean if requested ────────────────────────────────────────────
    if args.clean and WORKSPACES_DIR.exists():
        print("Cleaning existing workspaces...")
        shutil.rmtree(WORKSPACES_DIR)
        print("Done.\n")

    WORKSPACES_DIR.mkdir(parents=True, exist_ok=True)

    # ── Build ─────────────────────────────────────────────────────────
    built = []
    for i, record in enumerate(records, 1):
        task_id = record["task_id"]
        seq_num = record["seq_num"]
        diff = record.get("difficulty", "")
        label = f"task{seq_num:03d}_{task_id}"

        try:
            ws_path = build_one_workspace(record, target_level=args.target_level,
                                        budget_tokens=args.budget)
            built.append((ws_path, record))
            n_train = record.get("n_train", 0)
            n_test = record.get("n_test", 0)
            in_shape = "x".join(str(s) for s in record.get("input_shape", []))
            out_shape = "x".join(str(s) for s in record.get("output_shape", []))
            print(
                f"  [{i:3d}/{total}] {label}  "
                f"diff={diff:8s}  train={n_train}  test={n_test}  "
                f"in={in_shape}  out={out_shape}"
            )
        except Exception as e:
            print(f"  [{i:3d}/{total}] {label}  ERROR: {e}")
            continue

    # ── Write manifest ────────────────────────────────────────────────
    manifest_path = WORKSPACES_DIR / "manifest.jsonl"
    build_manifest(built, manifest_path)
    print(f"\nManifest written to: {manifest_path}")

    # ── Summary ───────────────────────────────────────────────────────
    print(f"\n{'='*60}")
    print(f"  Built: {len(built)}/{total} workspaces")
    print(f"  Location: {WORKSPACES_DIR}")
    print(f"  Manifest: {manifest_path}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
