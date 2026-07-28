import json
import os
import sys
import importlib.util


# Ensure the script's own directory is on sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gen import validate


def load_p(filepath):
    """Dynamically import module at filepath and return its p function."""
    spec = importlib.util.spec_from_file_location("candidate", filepath)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "p"):
        raise AttributeError(f"{filepath} does not define a 'p' function")
    return mod.p


def test_all(p, data, label="gen.validate()"):
    """Test p against every example in data (train + test), in order."""
    failed = 0
    passed = 0

    for split in ("train", "test"):
        for i, example in enumerate(data[split]):
            inp, expected = example["input"], example["output"]
            try:
                got = p(inp)
            except Exception as e:
                print(f"[{label} {split} {i}] ERROR: {e}")
                failed += 1
                continue

            if got == expected:
                print(f"[{label} {split} {i}] PASS")
                passed += 1
            else:
                print(f"[{label} {split} {i}] FAIL")
                print(f"  Input:\n{format_grid(inp)}")
                print(f"  Expected:\n{format_grid(expected)}")
                print(f"  Got:\n{format_grid(got)}")
                failed += 1

    return passed, failed


def test_arcgen(p, arcgen_data):
    """Test p against all arc-gen examples from data.json."""
    passed = 0
    failed = 0
    for i, example in enumerate(arcgen_data):
        inp, expected = example["input"], example["output"]
        try:
            got = p(inp)
        except Exception as e:
            print(f"[arc-gen {i}] ERROR: {e}")
            failed += 1
            continue

        if got == expected:
            passed += 1
            # Only print PASS for arc-gen at the summary level
            # (too many to print individually)
        else:
            print(f"[arc-gen {i}] FAIL")
            print(f"  Input:\n{format_grid(inp)}")
            print(f"  Expected:\n{format_grid(expected)}")
            print(f"  Got:\n{format_grid(got)}")
            failed += 1

    return passed, failed


def load_arcgen_from_data_json():
    """Load arc-gen examples from data.json if present."""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    data_json = os.path.join(script_dir, "data.json")
    if not os.path.exists(data_json):
        return []
    with open(data_json, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("arc-gen", [])


def format_grid(grid):
    """Pretty-print a 2D grid. All cells padded to the width of the widest value."""
    flat = [str(c) for row in grid for c in row]
    width = max(len(v) for v in flat) if flat else 1
    lines = []
    for row in grid:
        lines.append("  " + " ".join(str(c).rjust(width) for c in row))
    return "\n".join(lines)


def main():
    if len(sys.argv) > 1:
        filepath = sys.argv[1]
    else:
        filepath = os.path.join(os.path.dirname(os.path.abspath(__file__)), "baseline.py")

    # Print code length
    with open(filepath, "r", encoding="utf-8") as f:
        chars = len(f.read())
    print(f"Code length: {chars} chars\n")

    try:
        p = load_p(filepath)
    except Exception as e:
        print(f"Error loading {filepath}: {e}")
        sys.exit(1)

    # ── Phase 1: gen.validate() → official train+test examples ────────
    print("=" * 60)
    print("  Phase 1: gen.validate() — hand-crafted train/test examples")
    print("=" * 60)
    data = validate()
    passed_gv, failed_gv = test_all(p, data, label="gen")

    # ── Phase 2: data.json arc-gen — generated examples ───────────────
    arcgen_data = load_arcgen_from_data_json()
    if arcgen_data:
        print(f"\n{'=' * 60}")
        print(f"  Phase 2: data.json arc-gen — {len(arcgen_data)} generated examples")
        print(f"{'=' * 60}")
        passed_ag, failed_ag = test_arcgen(p, arcgen_data)
        print(f"\n[arc-gen] Passed: {passed_ag}, Failed: {failed_ag}")
    else:
        passed_ag, failed_ag = 0, 0

    # ── Summary ───────────────────────────────────────────────────────
    total_passed = passed_gv + passed_ag
    total_failed = failed_gv + failed_ag
    total = total_passed + total_failed

    print(f"\n{'─' * 60}")
    print(f"  VERIFICATION SUMMARY")
    print(f"{'─' * 60}")
    print(f"  gen.validate():  {passed_gv:>4} passed, {failed_gv:>4} failed")
    if arcgen_data:
        print(f"  data.json arc-gen: {passed_ag:>4} passed, {failed_ag:>4} failed  "
              f"({len(arcgen_data)} total)")
    print(f"  {'─' * 30}")
    print(f"  TOTAL:            {total_passed:>4} passed, {total_failed:>4} failed  "
          f"({total} total)")
    print(f"{'─' * 60}")

    sys.exit(0 if total_failed == 0 else 1)


if __name__ == "__main__":
    main()
