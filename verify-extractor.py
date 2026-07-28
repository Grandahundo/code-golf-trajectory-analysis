#!/usr/bin/env python3
"""
Extract & verify all code submissions from a Claude Code / EvalScope conversation JSON.
Outputs enriched JSON for the reviewer HTML.

Usage:
    python verify-extractor.py messages_CC.json [task_id]
"""

import json, re, sys, os, subprocess, tempfile

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BENCH_DIR = os.path.join(SCRIPT_DIR, "Code_Golf_Benchmark", "Start_test")

# ── code extraction ───────────────────────────────────────────

def extract_all_text(msg):
    """Get all text from a message (handles both string and list-of-blocks)."""
    content = msg.get('content', '')
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            t = part.get('type', '')
            if t in ('text', 'reasoning'):
                parts.append(part.get('text') or part.get('reasoning') or '')
        return '\n'.join(parts)
    return str(content) if content else ''


def extract_codes_from_text(text):
    """Extract all ```python blocks that define p, plus inline def p / p=lambda."""
    codes = []
    # Python code blocks
    blocks = re.findall(r'```(?:python)?\s*\n(.*?)```', text, re.DOTALL)
    for b in blocks:
        b = b.strip()
        if not b: continue
        if re.search(r'(def\s+p\s*\(|p\s*=\s*lambda)', b):
            codes.append(b)
    return codes


# ── verification ──────────────────────────────────────────────

def verify_codes_batch(codes, gen_path, data_path):
    """Verify multiple codes in one subprocess call. Returns list of result dicts."""
    if not codes:
        return []

    if not os.path.exists(gen_path) or not os.path.exists(data_path):
        return [{'passed': False, 'byte_count': len(c.encode('utf-8')),
                 'error': 'gen.py or data.json not found'} for c in codes]

    # Copy gen.py + common.py to temp so imports work
    gen_dir = os.path.dirname(gen_path)
    import shutil

    with tempfile.TemporaryDirectory(prefix='golf_verify_') as tmp:
        # Copy supporting files
        tmp_gen = os.path.join(tmp, 'gen.py')
        shutil.copy(gen_path, tmp_gen)
        common_src = os.path.join(gen_dir, '..', 'common.py')
        if os.path.exists(common_src):
            shutil.copy(common_src, os.path.join(tmp, 'common.py'))
        # Also check for common.py next to gen.py
        common_src2 = os.path.join(gen_dir, 'common.py')
        if os.path.exists(common_src2):
            shutil.copy(common_src2, os.path.join(tmp, 'common.py'))

        codes_path = os.path.join(tmp, 'codes.json')
        with open(codes_path, 'w') as f:
            json.dump(codes, f)

        harness = f'''
import json, sys, os, importlib.util, traceback

sys.path.insert(0, {tmp!r})
spec = importlib.util.spec_from_file_location("gen", os.path.join({tmp!r}, "gen.py"))
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

with open({codes_path!r}) as f:
    codes = json.load(f)

with open({data_path!r}) as f:
    data = json.load(f)

all_cases = []
for split in ("train", "test"):
    for ex in data.get(split, []):
        all_cases.append(ex)
for ex in data.get("arc-gen", []):
    all_cases.append(ex)

results = []
for ci, code in enumerate(codes):
    bc = len(code.encode('utf-8'))
    # Try compile
    try:
        compile(code, '<candidate>', 'exec')
    except SyntaxError as e:
        results.append({{"byte_count": bc, "passed": False, "error": f"SyntaxError: {{e}}"}})
        continue

    # Write + load
    cpath = os.path.join({tmp!r}, f'c_{{ci}}.py')
    with open(cpath, 'w') as f:
        f.write(code)
    spec2 = importlib.util.spec_from_file_location(f'cand_{{ci}}', cpath)
    cand = importlib.util.module_from_spec(spec2)
    try:
        spec2.loader.exec_module(cand)
    except Exception as e:
        results.append({{"byte_count": bc, "passed": False, "error": f"Import: {{e}}"}})
        continue

    if not hasattr(cand, 'p') or not callable(cand.p):
        results.append({{"byte_count": bc, "passed": False, "error": "p not defined/callable"}})
        continue

    p = cand.p
    passed = 0; failed = 0; errors = 0; first_fail = None
    import copy
    for ex in all_cases:
        inp = copy.deepcopy(ex["input"])
        expected = ex["output"]
        try:
            got = p(inp)
            # Handle in-place modification (returns None) vs return new grid
            if got is None:
                got = inp
            if got == expected:
                passed += 1
            else:
                failed += 1
                if first_fail is None:
                    first_fail = {{"input": str(ex["input"])[:120], "expected": str(expected)[:120], "got": str(got)[:120]}}
        except Exception as e:
            errors += 1
            if first_fail is None:
                first_fail = {{"input": str(ex["input"])[:100], "error": str(e)[:200]}}

    total = len(all_cases)
    success = failed == 0 and errors == 0 and passed > 0
    results.append({{
        "byte_count": bc,
        "passed": success,
        "passed_count": passed,
        "total_count": total,
        "failed": failed,
        "errors": errors,
        "error": "" if success else f"{{passed}}/{{total}} passed ({{failed}} fail, {{errors}} err)",
        "first_fail": first_fail
    }})

print(json.dumps(results))
'''
        harness_path = os.path.join(tmp, 'harness.py')
        with open(harness_path, 'w') as f:
            f.write(harness)

        try:
            result = subprocess.run(
                ['python3', harness_path],
                capture_output=True, text=True, timeout=120,
                cwd=tmp
            )
            if result.returncode == 0 and result.stdout.strip():
                return json.loads(result.stdout)
            return [{'byte_count': len(c.encode('utf-8')), 'passed': False,
                     'error': result.stderr[:200] if result.stderr else 'harness failed'} for c in codes]
        except subprocess.TimeoutExpired:
            return [{'byte_count': len(c.encode('utf-8')), 'passed': False,
                     'error': 'timeout'} for c in codes]
        except Exception as e:
            return [{'byte_count': len(c.encode('utf-8')), 'passed': False,
                     'error': str(e)[:200]} for c in codes]


# ── main ──────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print("Usage: python verify-extractor.py <messages.json> [task_id]")
        sys.exit(1)

    json_path = sys.argv[1]
    with open(json_path) as f:
        msgs = json.load(f)

    if not isinstance(msgs, list):
        print("Expected JSON array"); sys.exit(1)

    # Auto-detect task ID
    task_id = sys.argv[2] if len(sys.argv) > 2 else None
    if not task_id:
        for m in msgs:
            text = extract_all_text(m)
            m_id = re.search(r'ID:\s*(\d+)', text)
            if m_id:
                task_id = m_id.group(1); break
    print(f"Task: {task_id or 'unknown'}")

    # Find task files
    gen_path, data_path = None, None
    if task_id:
        for base in [BENCH_DIR]:
            g = os.path.join(base, 'generator', f'task{task_id}.py')
            d = os.path.join(base, 'tasks', f'task{task_id}.json')
            if os.path.exists(g) and os.path.exists(d):
                gen_path, data_path = g, d; break
            # Also try golf-bench
            g2 = os.path.join(SCRIPT_DIR, '..', 'golf-bench', 'code-golf', 'google-code-golf-2025', f'task{task_id}.json')
            g2gen = os.path.join(SCRIPT_DIR, '..', 'golf-bench', 'wanderer-cc_golf', 'ARC-GEN', 'tasks', 'training', f'task{task_id}.py')
            if os.path.exists(g2gen) and os.path.exists(g2):
                gen_path, data_path = g2gen, g2; break

    if gen_path:
        print(f"Gen:  {gen_path}")
        print(f"Data: {data_path}")
    else:
        print("Task files not found — codes will not be verified")

    # Collect all codes across messages (dedup by content)
    seen_hashes = set()
    all_code_refs = []  # (msg_index, code_string)

    for i, msg in enumerate(msgs):
        if msg.get('role') != 'assistant': continue
        text = extract_all_text(msg)
        codes = extract_codes_from_text(text)
        for code in codes:
            h = hash(code.strip())
            if h not in seen_hashes:
                seen_hashes.add(h)
                all_code_refs.append((i, code))
            else:
                all_code_refs.append((i, code))  # keep dupes for per-msg display

    print(f"Total code blocks: {len(all_code_refs)}")

    # Batch verify all unique codes
    unique_codes = []
    unique_hashes = set()
    for _, code in all_code_refs:
        h = hash(code.strip())
        if h not in unique_hashes:
            unique_hashes.add(h)
            unique_codes.append(code)

    if gen_path and unique_codes:
        print(f"Verifying {len(unique_codes)} unique codes...")
        verify_results = verify_codes_batch(unique_codes, gen_path, data_path)
        # Build lookup: code_hash -> result
        verify_map = {}
        for code, res in zip(unique_codes, verify_results):
            verify_map[hash(code.strip())] = res
        print(f"  Passed: {sum(1 for r in verify_results if r.get('passed'))}/{len(verify_results)}")
    else:
        verify_map = {}

    # Build enriched messages
    enriched = []
    for i, msg in enumerate(msgs):
        entry = dict(msg)
        entry['_codes'] = []

        if msg.get('role') == 'assistant':
            text = extract_all_text(msg)
            codes = extract_codes_from_text(text)
            for code in codes:
                h = hash(code.strip())
                v = verify_map.get(h, {})
                entry['_codes'].append({
                    'code': code,
                    'byte_count': v.get('byte_count', len(code.encode('utf-8'))),
                    'passed': v.get('passed'),
                    'error': v.get('error', ''),
                    'passed_count': v.get('passed_count'),
                    'total_count': v.get('total_count'),
                    'verified': h in verify_map
                })

        enriched.append(entry)

    out_path = json_path.replace('.json', '_enriched.json')
    with open(out_path, 'w') as f:
        json.dump(enriched, f, ensure_ascii=False, indent=2)

    verified_count = sum(1 for m in enriched for c in m.get('_codes', []) if c.get('verified'))
    passed_count = sum(1 for m in enriched for c in m.get('_codes', []) if c.get('passed'))
    print(f"\nOutput: {out_path}")
    print(f"Messages: {len(enriched)}")
    print(f"Total code blocks: {sum(len(m.get('_codes',[])) for m in enriched)}")
    print(f"Verified: {verified_count}  Passed: {passed_count}")


if __name__ == "__main__":
    main()
