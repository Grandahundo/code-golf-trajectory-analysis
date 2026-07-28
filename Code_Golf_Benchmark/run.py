#!/usr/bin/env python3
"""
Code Golf Benchmark — EvalScope Agent Bridge (Unified Runner).

Runs Code Golf tasks through EvalScope's External Agent Bridge. Supports two
environments and five agent CLIs, all selectable via command-line flags.

Architecture:
  ┌──────────────┐     ┌───────────────┐     ┌──────────────────┐
  │  Agent CLI    │────▶│  Bridge Proxy  │────▶│  Backend Model    │
  │  (claude-code │     │  (protocol     │     │  (qwen-plus,      │
  │   / codex /   │◀────│   translation) │◀────│   deepseek, ...)  │
  │   gemini-cli  │     └───────────────┘     └──────────────────┘
  │   / hermes /  │
  │   opencode)   │
  └──────┬───────┘
         │
         ▼
  ┌──────────────────────────────────────────────┐
  │  Environment                                   │
  │  --mode local  → LocalAgentEnvironment         │
  │  --mode docker → EnclaveAgentEnvironment       │
  └──────────────────────────────────────────────┘

Usage:
    # ── Local mode (pre-built workspaces required) ──────────────
    python run.py --mode local --limit 3
    python run.py --mode local --agent codex --limit 3
    python run.py --mode local --all --model deepseek-v3

    # ── Docker mode (image required) ────────────────────────────
    python run.py --mode docker --limit 3
    python run.py --mode docker --agent codex --all
    python run.py --mode docker --agent gemini-cli --limit 3

    # ── Task selection ──────────────────────────────────────────
    python run.py --mode local --tasks 256,214,329
    python run.py --mode local --difficulty 中等 --limit 10

    # ── Model configuration ─────────────────────────────────────
    python run.py --mode local --model qwen-plus \\
        --api-url https://dashscope.aliyuncs.com/compatible-mode/v1 \\
        --api-key sk-xxx

    # ── Or via environment variables ────────────────────────────
    EVALSCOPE_MODEL=qwen-plus EVALSCOPE_API_KEY=sk-xxx \\
        python run.py --mode local --all

Requirements:
    pip install evalscope              # for both modes
    pip install evalscope[sandbox]     # additionally for --mode docker
    # Agent CLIs (local mode) — install the one you need:
    npm install -g @anthropic-ai/claude-code       # for --agent claude-code
    npm install -g @openai/codex                   # for --agent codex
    npm install -g @google/gemini-cli              # for --agent gemini-cli
    npm install -g opencode-ai                     # for --agent opencode
    curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash  # hermes
    docker build -f Dockerfile.agent -t code-golf-agent:latest .  # for docker
"""

import argparse
import asyncio
import importlib
import json
import os
import shutil

# Register the custom agent runner with EvalScope (side-effect import).
# This makes ``--agent custom`` work with any user-provided CLI binary.
import custom_agent_runner  # noqa: F401
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# ═══════════════════════════════════════════════════════════════════════════════
# Layer 1: Constants & Paths
# ═══════════════════════════════════════════════════════════════════════════════

SCRIPT_DIR = Path(os.path.dirname(os.path.abspath(__file__)))
START_TEST = SCRIPT_DIR / "Start_test"
DATASET_FILE = START_TEST / "code_golf_selected.jsonl"
WORKSPACES_DIR = START_TEST / "workspaces"
MANIFEST_FILE = WORKSPACES_DIR / "manifest.jsonl"

# ── Model defaults (env vars with fallbacks) ──────────────────────────────
DEFAULT_API_URL = os.environ.get(
    "EVALSCOPE_API_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"
)
DEFAULT_API_KEY = os.environ.get("EVALSCOPE_API_KEY", "<your-api-key>")
DEFAULT_MODEL = os.environ.get("EVALSCOPE_MODEL", "qwen-plus")

# ── Runtime defaults ─────────────────────────────────────────────────────
DEFAULT_IMAGE = os.environ.get("CODE_GOLF_IMAGE", "code-golf-agent:latest")
TASK_TIMEOUT = float(os.environ.get("TASK_TIMEOUT", "14400"))  # 4 hours
CONTAINER_WORKDIR = "/workspace"

# Files mounted read-only into Docker containers
DOCKER_SHARED_MOUNTS = {
    "common.py": "common.py",
    "verify.py": "verify.py",
    "agent.md": "agent.md",
    "CLAUDE.md": "CLAUDE.md",
}

# ── Model pricing ($ / 1 000 tokens) ────────────────────────────────────
# Prices are approximate list prices — adjust for your provider / contract.
MODEL_PRICING: Dict[str, tuple] = {
    # (input_price_per_1K, output_price_per_1K)
    "qwen-plus":       (0.0005,  0.002),
    "qwen-turbo":      (0.0003,  0.001),
    "qwen-max":        (0.002,   0.008),
    "deepseek-v3":     (0.00027, 0.0011),
    "deepseek-r1":     (0.00055, 0.00219),
    "gpt-4o":          (0.0025,  0.01),
    "gpt-4o-mini":     (0.00015, 0.0006),
    "claude-3.5-sonnet": (0.003, 0.015),
}
DEFAULT_PRICING = (0.0005, 0.002)  # fallback when model not in table

# ── Budget prompt template ──────────────────────────────────────────────
_BUDGET_HINT = (
    "\n## 💰 Token Budget — CRITICAL\n"
    "Your token budget for this task is **STRICTLY LIMITED to ≤{budget:,} tokens** "
    "(~${cost:.4f}).\n"
    "**The system will CUT OFF all access when the budget is exhausted.** "
    "After cutoff you CANNOT make any more API requests.\n\n"
    "**Rules to avoid losing your work:**\n"
    "1. Save intermediate working versions in `workdir/` regularly.\n"
    "2. **Before ~80% of budget is used, save `workdir/Final.py`** with your "
    "current best solution. Then you may continue optimizing.\n"
    "3. If the system says `BUDGET EXHAUSTED — SAVE NOW`, **immediately** write "
    "your best solution to `workdir/Final.py` and STOP — that is your last chance.\n"
    "4. Length is measured as the byte count of Final.py.\n"
)


# ═══════════════════════════════════════════════════════════════════════════════
# Layer 2: Shared Utilities — Data Loading & Filtering
# ═══════════════════════════════════════════════════════════════════════════════

def load_dataset() -> List[Dict]:
    """Load task records from code_golf_selected.jsonl."""
    if not DATASET_FILE.exists():
        print(f"[ERROR] Dataset file not found: {DATASET_FILE}")
        sys.exit(1)
    records = []
    with open(DATASET_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def load_manifest() -> Dict[int, Dict]:
    """Load workspace manifest, indexed by task_id for fast lookup."""
    if not MANIFEST_FILE.exists():
        return {}
    index = {}
    with open(MANIFEST_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                entry = json.loads(line)
                index[entry["task_id"]] = entry
    return index


def filter_dataset(
    records: List[Dict],
    task_ids: Optional[List[int]] = None,
    limit: Optional[int] = None,
    difficulty: Optional[str] = None,
) -> List[Dict]:
    """Filter dataset records by various criteria."""
    if task_ids:
        ids_set = set(task_ids)
        records = [r for r in records if r["task_id"] in ids_set]
    if difficulty:
        diff_map = {"easy": "简单", "medium": "中等", "hard": "困难"}
        diff = diff_map.get(difficulty, difficulty)
        records = [r for r in records if r.get("difficulty") == diff]
    if limit:
        records = records[:limit]
    return records


# ═══════════════════════════════════════════════════════════════════════════════
# Layer 2: Shared Utilities — Model Factory
# ═══════════════════════════════════════════════════════════════════════════════

# EvalScope imports — deferred so --help works without evalscope installed
_external_agent_available = False
_enclave_available = False


def _check_evalscope():
    """Lazy-import EvalScope modules. Exits with a clear message if missing."""
    global _external_agent_available, _enclave_available
    try:
        global ExternalAgentConfig, run_external_agent
        global AgentEnvironment, Sample, LocalAgentEnvironment
        global Model, GenerateConfig, ModelAPI, ModelOutput
        global ChatMessage, ToolInfo, GC

        from evalscope.agent.external import ExternalAgentConfig
        from evalscope.agent.external.adapter import run_external_agent
        from evalscope.agent.environments.local import LocalAgentEnvironment
        from evalscope.api.agent import AgentEnvironment
        from evalscope.api.dataset import Sample
        from evalscope.api.model import Model, GenerateConfig, ModelAPI
        from evalscope.api.model.model_output import ModelOutput
        from evalscope.api.messages import ChatMessage
        from evalscope.api.tool import ToolInfo
        from evalscope.api.model.generate_config import GenerateConfig as GC
        _external_agent_available = True
    except ImportError as e:
        print(f"[ERROR] EvalScope not installed: {e}")
        print("  Run: pip install evalscope")
        sys.exit(1)

    # Docker mode extras
    try:
        global EnclaveAgentEnvironment
        from evalscope.agent.environments.enclave import EnclaveAgentEnvironment
        _enclave_available = True
    except ImportError:
        pass  # Only needed for --mode docker


def _estimate_cost(model_name: str, prompt_tokens: int,
                   completion_tokens: int) -> float:
    """Estimate USD cost from model pricing table."""
    input_price, output_price = MODEL_PRICING.get(
        model_name, DEFAULT_PRICING
    )
    return (prompt_tokens / 1000) * input_price + \
           (completion_tokens / 1000) * output_price


class BudgetExceededError(Exception):
    """Raised when a task's token budget is exhausted."""


class BudgetModel:
    """Token-budget-aware wrapper around a :class:`Model`.

    Intercepts ``generate()`` calls, accumulates token usage across the
    lifetime of a single task, and raises :class:`BudgetExceededError`
    when the cumulative total exceeds ``budget_tokens``.

    Thread-safe: ``generate()`` is called by the Bridge from
    ``asyncio.to_thread``, so a plain ``threading.Lock`` is sufficient.
    """

    # ── Synthetic "grace turn" message ──────────────────────────────
    _GRACE_MESSAGE = (
        "## ⛔ BUDGET EXHAUSTED — LAST CHANCE\n\n"
        "Your token budget has been completely used up. You CANNOT make "
        "any more API requests — every subsequent call will return this "
        "same message.\n\n"
        "**Your ONLY remaining option:**\n"
        "1. Write the shortest VALID solution you have to `workdir/Final.py` "
        "(use the Write tool or Bash: `cat > workdir/Final.py`).\n"
        "2. Verify it one last time: `python verify.py workdir/Final.py`.\n"
        "3. STOP — do not make any more API calls.\n\n"
        "If you have already saved `workdir/Final.py`, stop immediately.\n"
        "The system will salvage the best valid solution from `workdir/`."
    )

    def __init__(self, model: "Model", budget_tokens: int) -> None:
        if budget_tokens <= 0:
            raise ValueError("BudgetModel requires budget_tokens > 0")
        self._model = model
        self._budget = budget_tokens
        self._lock = threading.Lock()
        self._cumulative_prompt = 0
        self._cumulative_completion = 0
        self._exceeded = False
        self._grace_given = False

    # ── Passthrough properties ──────────────────────────────────────
    @property
    def name(self) -> str:
        return self._model.name

    @property
    def api(self):
        return self._model.api

    @property
    def config(self):
        return self._model.config

    # ── Budget tracking ─────────────────────────────────────────────
    @property
    def prompt_tokens(self) -> int:
        return self._cumulative_prompt

    @property
    def completion_tokens(self) -> int:
        return self._cumulative_completion

    @property
    def total_tokens(self) -> int:
        return self._cumulative_prompt + self._cumulative_completion

    @property
    def exceeded(self) -> bool:
        return self._exceeded

    # ── Synthetic grace response ────────────────────────────────────
    def _make_grace_output(self) -> "ModelOutput":
        """Return a synthetic ModelOutput that tells the agent to save."""
        from evalscope.api.model.model_output import ModelOutput, ChatCompletionChoice
        from evalscope.api.messages import ChatMessageAssistant

        choice = ChatCompletionChoice.from_content(self._GRACE_MESSAGE)
        return ModelOutput(
            model=self._model.name, choices=[choice],
            metadata={"source": "budget.grace_turn"},
        )

    # ── Intercepted generate (sync) ─────────────────────────────────
    def generate(self, input, tools=None, tool_choice=None, config=None):
        with self._lock:
            if self.total_tokens >= self._budget:
                self._exceeded = True
                if not self._grace_given:
                    self._grace_given = True
                    # First time: give the agent one grace turn to save.
                    return self._make_grace_output()
                raise BudgetExceededError(
                    f"Token budget exhausted: "
                    f"{self.total_tokens:,}/{self._budget:,} tokens used"
                )

        # Call the real model (outside lock — the API call takes time).
        result = self._model.generate(
            input, tools=tools, tool_choice=tool_choice, config=config
        )

        # Accumulate usage from this call.
        if result.usage is not None:
            with self._lock:
                self._cumulative_prompt += result.usage.input_tokens
                self._cumulative_completion += result.usage.output_tokens

        return result

    # ── Intercepted generate_async (async, used for streaming) ──────
    async def generate_async(self, input, tools=None, tool_choice=None,
                             config=None):
        with self._lock:
            if self.total_tokens >= self._budget:
                self._exceeded = True
                if not self._grace_given:
                    self._grace_given = True
                    # First time: give the agent one grace turn to save.
                    return self._make_grace_output()
                raise BudgetExceededError(
                    f"Token budget exhausted: "
                    f"{self.total_tokens:,}/{self._budget:,} tokens used"
                )

        # Call the real model (outside lock — await suspends).
        result = await self._model.generate_async(
            input, tools=tools, tool_choice=tool_choice, config=config
        )

        # Accumulate usage from this call.
        if result.usage is not None:
            with self._lock:
                self._cumulative_prompt += result.usage.input_tokens
                self._cumulative_completion += result.usage.output_tokens

        return result


def make_model(model_name: str, api_url: str, api_key: str,
               max_tokens: int = 32000) -> "Model":
    """
    Create a Model backed by OpenAI-compatible API for the Agent Bridge.

    The Bridge Proxy intercepts CLI API calls (Anthropic Messages or
    OpenAI Responses), translates them to OpenAI Chat Completions, then
    calls ``model.generate()`` to forward the translated request to the
    backend.  We use EvalScope's built-in ``OpenAICompatibleAPI`` which
    handles the actual HTTP call.
    """
    from evalscope.models.openai_compatible import OpenAICompatibleAPI

    api = OpenAICompatibleAPI(
        model_name=model_name,
        base_url=api_url,
        api_key=api_key,
    )
    return Model(api=api, config=GenerateConfig(max_tokens=max_tokens))


# ═══════════════════════════════════════════════════════════════════════════════
# Layer 2b: Budget Salvage — recover the best valid solution when budget cuts off
# ═══════════════════════════════════════════════════════════════════════════════


async def _salvage_best_solution(
    work_dir: Path,
    verify_script: Path,
    *,
    exec_fn=None,  # async (cmd, **kw) -> ExecResult — for Docker mode
) -> Dict:
    """Scan workdir for the shortest passing .py file.

    Used as a fallback when the agent's token budget is exhausted before
    it explicitly saves ``workdir/Final.py``.  Tries every ``.py`` file
    in ``work_dir``, keeps the shortest byte-count that passes verify,
    and writes it back as ``Final.py``.

    Returns a dict suitable for use as a ``hook_result``.
    """
    final_py = work_dir / "Final.py"

    # Shortcut: if Final.py already exists and passes, use it.
    if final_py.exists():
        return await _verify_one(final_py, verify_script, exec_fn=exec_fn)

    # Scan for all .py files (excluding verify.py, common.py, gen.py).
    candidates = sorted(
        [p for p in work_dir.glob("*.py")
         if p.name not in ("verify.py", "common.py", "gen.py")],
        key=lambda p: p.stat().st_size,  # shortest first
    )
    if not candidates:
        return {"passed": False, "code_bytes": 0,
                "error": "No .py files found in workdir to salvage"}

    best: Optional[Dict] = None
    for cand in candidates:
        result = await _verify_one(cand, verify_script, exec_fn=exec_fn)
        if result.get("passed"):
            if best is None or result["code_bytes"] < best["code_bytes"]:
                best = result
                best["_candidate"] = str(cand)

    if best is None:
        return {"passed": False, "code_bytes": 0,
                "error": f"Scanned {len(candidates)} .py files, none passed verify"}

    # Write the best candidate as Final.py
    try:
        best_code = best.get("_code", "")
        if best_code:
            final_py.write_text(best_code, encoding="utf-8")
    except Exception:
        pass

    best.setdefault("salvaged", True)
    return best


async def _verify_one(
    py_file: Path,
    verify_script: Path,
    *,
    exec_fn=None,
) -> Dict:
    """Run verify.py against a single .py file. Returns {passed, code_bytes, ...}."""
    code_bytes = 0
    try:
        code_bytes = py_file.stat().st_size
    except Exception:
        pass

    if not verify_script.exists():
        return {"passed": False, "code_bytes": code_bytes,
                "error": "verify.py not found"}

    try:
        if exec_fn is not None:
            # Docker mode — use env.exec
            result = await exec_fn(
                ["python", str(verify_script), str(py_file)],
                timeout=120,
            )
            passed = result.returncode == 0
            return {
                "passed": passed,
                "code_bytes": code_bytes,
                "stdout": (result.stdout or "")[-500:],
                "stderr": (result.stderr or "")[-500:] if not passed else "",
                "returncode": result.returncode,
            }
        else:
            # Local mode — asyncio subprocess
            proc = await asyncio.create_subprocess_exec(
                sys.executable, str(verify_script), str(py_file),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=str(py_file.parent.parent),  # workspace root
            )
            stdout_bytes, stderr_bytes = await proc.communicate()
            passed = proc.returncode == 0
            return {
                "passed": passed,
                "code_bytes": code_bytes,
                "stdout": stdout_bytes.decode("utf-8", errors="replace").strip(),
                "stderr": stderr_bytes.decode("utf-8", errors="replace").strip()
                if not passed else "",
                "returncode": proc.returncode,
            }
    except Exception as e:
        return {"passed": False, "code_bytes": code_bytes, "error": str(e)}


# ═══════════════════════════════════════════════════════════════════════════════
# Layer 3: Mode-Specific — Local
# ═══════════════════════════════════════════════════════════════════════════════

def check_local_prerequisites(records: List[Dict]) -> None:
    """Verify workspaces exist for all selected tasks."""
    manifest = load_manifest()
    missing = []
    for r in records:
        tid = r["task_id"]
        if tid not in manifest or not Path(manifest[tid].get("workspace_path", "")).exists():
            missing.append(tid)

    if missing:
        print(f"[WARN] {len(missing)} workspace(s) missing, e.g. task_id={missing[:5]}...")
        print("  Run: python build_workspaces.py")
        if len(missing) == len(records):
            print("[ERROR] No workspaces found. Cannot continue in local mode.")
            sys.exit(1)


def build_local_environment(workspace_path: str) -> "LocalAgentEnvironment":
    """Create a LocalAgentEnvironment pointed at the pre-built workspace."""
    return LocalAgentEnvironment(working_dir=workspace_path)


def build_local_instruction(workspace_path: str) -> str:
    """Read the agent prompt from the workspace's evalscope_config.json."""
    config_file = Path(workspace_path) / "evalscope_config.json"
    if config_file.exists():
        with open(config_file, "r", encoding="utf-8") as f:
            ws_config = json.load(f)
        return ws_config.get("prompt", "")
    return "read agent.md and start working"


async def local_post_run_hook(
    env: "AgentEnvironment",
    run_result: Any,
    sample: "Sample",
) -> str:
    """
    Post-run hook for local mode.

    Checks the local filesystem for workdir/Final.py, runs verify.py
    via asyncio subprocess, and returns a JSON summary.

    Also saves the agent's raw stdout to ``workdir/agent_stdout.txt``
    inside the workspace for later CoT analysis.
    """
    workspace = getattr(env, "_working_dir", "")
    work_path = Path(workspace) if workspace else Path(".")

    # ── Save agent's raw stdout for CoT analysis ────────────────────
    agent_stdout = getattr(run_result, 'output', '') or ''
    try:
        (work_path / "workdir" / "agent_stdout.txt").write_text(
            agent_stdout, encoding="utf-8"
        )
    except Exception:
        pass

    final_py = work_path / "workdir" / "Final.py"

    verify_script = work_path / "verify.py"
    work_dir = work_path / "workdir"

    if not final_py.exists():
        # Agent never produced Final.py — try to salvage from workdir.
        _salvaged = await _salvage_best_solution(
            work_dir, verify_script
        )
        _salvaged["agent_stdout_bytes"] = len(agent_stdout)
        return json.dumps(_salvaged)

    # Final.py exists — verify it.  If it fails, attempt salvage.
    try:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, str(verify_script), str(final_py),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(work_path),
        )
        stdout_bytes, stderr_bytes = await proc.communicate()
        stdout = stdout_bytes.decode("utf-8", errors="replace")
        stderr = stderr_bytes.decode("utf-8", errors="replace")
        passed = proc.returncode == 0
        code_bytes = final_py.stat().st_size

        if passed:
            return json.dumps({
                "passed": True,
                "code_bytes": code_bytes,
                "stdout": stdout.strip(),
                "returncode": proc.returncode,
                "agent_stdout_bytes": len(agent_stdout),
            })

        # Final.py exists but failed verify — salvage from workdir.
        _salvaged = await _salvage_best_solution(
            work_dir, verify_script
        )
        if _salvaged.get("passed"):
            _salvaged["note"] = "Final.py failed verify but salvaged from workdir"
        _salvaged["agent_stdout_bytes"] = len(agent_stdout)
        return json.dumps(_salvaged)

    except Exception as e:
        return json.dumps({
            "passed": False,
            "code_bytes": final_py.stat().st_size if final_py.exists() else 0,
            "error": str(e),
        })


# ═══════════════════════════════════════════════════════════════════════════════
# Layer 3: Mode-Specific — Docker
# ═══════════════════════════════════════════════════════════════════════════════

def check_docker_prerequisites(image: str) -> None:
    """Verify Docker daemon is running and the agent image exists."""
    if not _enclave_available:
        print("[ERROR] EnclaveAgentEnvironment not available.")
        print("  Run: pip install evalscope[sandbox]")
        sys.exit(1)

    # Check Docker daemon
    try:
        result = subprocess.run(
            ["docker", "info"], capture_output=True, text=True, timeout=10
        )
        if result.returncode != 0:
            print("[ERROR] Docker daemon not running or not accessible.")
            print(f"  docker info returned: {result.stderr[:200]}")
            sys.exit(1)
    except FileNotFoundError:
        print("[ERROR] docker command not found. Is Docker installed?")
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print("[ERROR] docker info timed out. Is Docker daemon running?")
        sys.exit(1)

    # Check image
    result = subprocess.run(
        ["docker", "image", "inspect", image],
        capture_output=True, text=True, timeout=10,
    )
    if result.returncode != 0:
        print(f"[ERROR] Docker image '{image}' not found.")
        print(f"  Build it: docker build -f Dockerfile.agent -t {image} .")
        sys.exit(1)


async def _salvage_docker_solutions(
    env: "AgentEnvironment",
    container_workdir: str,
    host_out: Path,
) -> Dict:
    """Salvage the best passing .py file from inside a Docker container.

    Lists every ``.py`` file in ``<container_workdir>/workdir/``, runs
    verify.py on each inside the container, and returns the result for
    the shortest passing candidate.  Writes the winner back as Final.py
    and extracts it to the host.
    """
    workdir = f"{container_workdir}/workdir"
    verify_py = f"{container_workdir}/verify.py"

    # List .py files, sorted by size (smallest first).
    try:
        ls = await env.exec(
            ["bash", "-c",
             f"cd {workdir} && ls -1S *.py 2>/dev/null || true"],
            timeout=15,
        )
        py_files = [
            f.strip() for f in (ls.stdout or "").split("\n") if f.strip()
        ]
        # Exclude known utility files
        py_files = [f for f in py_files
                    if f not in ("verify.py", "common.py", "gen.py")]
    except Exception:
        py_files = []

    if not py_files:
        return {"passed": False, "code_bytes": 0,
                "error": "No .py files in container workdir to salvage"}

    best: Optional[Dict] = None
    for fname in py_files:
        fpath = f"{workdir}/{fname}"
        try:
            vr = await env.exec(
                ["python", verify_py, fpath],
                cwd=container_workdir,
                timeout=120,
            )
        except Exception:
            continue
        if vr.returncode != 0:
            continue
        # Get byte count
        try:
            wc = await env.exec(["wc", "-c", fpath], timeout=10)
            cb = int((wc.stdout or "0").split()[0])
        except Exception:
            cb = 0
        if best is None or cb < best.get("code_bytes", float("inf")):
            try:
                cat = await env.exec(["cat", fpath], timeout=10)
                code = cat.stdout or ""
            except Exception:
                code = ""
            best = {
                "passed": True, "code_bytes": cb,
                "stdout": (vr.stdout or "")[-500:],
                "returncode": 0,
                "_code": code, "_fname": fname,
            }

    if best is None:
        return {"passed": False, "code_bytes": 0,
                "error": f"Scanned {len(py_files)} .py files, none passed verify"}

    # Write the winner as Final.py (container + host).
    _winner = best.get("_code", "")
    if _winner:
        try:
            # Write to container via heredoc
            await env.exec(
                ["bash", "-c",
                 f"cat > {workdir}/Final.py << 'EOFSAVE'\n{_winner}\nEOFSAVE"],
                timeout=10,
            )
        except Exception:
            pass
        try:
            (host_out / "Final.py").write_text(_winner, encoding="utf-8")
        except Exception:
            pass
        (host_out / ".salvaged").write_text(
            f"salvaged from: {best.get('_fname', 'unknown')}"
        )

    best.setdefault("salvaged", True)
    return best


def build_docker_volumes(record: Dict) -> Dict[str, Dict[str, str]]:
    """
    Build Docker volumes dict for a single task.

    Shared files (common.py, verify.py, agent.md, CLAUDE.md) are mounted
    read-only from Start_test/. Task-specific gen.py and data.json are
    mounted read-only from their respective paths.
    """
    volumes: Dict[str, Dict[str, str]] = {}

    # Shared files
    for fname, mount_name in DOCKER_SHARED_MOUNTS.items():
        host_path = START_TEST / fname
        if host_path.exists():
            volumes[str(host_path.resolve())] = {
                "bind": f"{CONTAINER_WORKDIR}/{mount_name}",
                "mode": "ro",
            }

    # Task-specific gen.py
    gen_host = START_TEST / record["gen_file"]
    if gen_host.exists():
        volumes[str(gen_host.resolve())] = {
            "bind": f"{CONTAINER_WORKDIR}/gen.py",
            "mode": "ro",
        }

    # Task-specific data.json
    data_host = START_TEST / record["data_file"]
    if data_host.exists():
        volumes[str(data_host.resolve())] = {
            "bind": f"{CONTAINER_WORKDIR}/data.json",
            "mode": "ro",
        }

    return volumes


def build_docker_environment(
    image: str, volumes: Dict[str, Dict[str, str]], timeout: float
) -> "EnclaveAgentEnvironment":
    """Create an EnclaveAgentEnvironment with Docker sandbox config."""
    return EnclaveAgentEnvironment(
        engine="docker",
        sandbox_config={
            "image": image,
            "working_dir": CONTAINER_WORKDIR,
            "volumes": volumes,
            "network_enabled": True,
            "remove_on_exit": True,
            "memory_limit": "4g",
            "cpu_limit": 2.0,
        },
        timeout=timeout + 300,
    )


def build_docker_instruction(task_id: int, seq_num: int,
                             target_level: str = "hard",
                             target_chars: int = 0,
                             budget_tokens: int = 0) -> str:
    """Build the agent prompt inline for Docker mode.

    Args:
        task_id: The task's numeric ID.
        seq_num: The task's sequence number.
        target_level: "easy" (Q50), "medium" (Q25), or "hard" (Best).
        target_chars: Reference character count for the target level.
        budget_tokens: Token budget (0 = no budget).
    """
    if target_chars:
        _target_hint = (
            f"\n## 🎯 Target\n"
            f"This task's target difficulty is **{target_level.upper()}**. "
            f"The reference solution size is **≤{target_chars} characters**. "
            f"Your goal is to write a correct solution that is this short or shorter.\n"
        )
    else:
        _target_hint = ""

    if budget_tokens > 0:
        _budget_price = _estimate_cost("", budget_tokens, 0)
        _budget_hint = _BUDGET_HINT.format(
            budget=budget_tokens, cost=_budget_price
        )
    else:
        _budget_hint = ""

    return (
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
    )


async def docker_post_run_hook(
    env: "AgentEnvironment",
    run_result: Any,
    sample: "Sample",
    output_dir: Path,
) -> str:
    """
    Post-run hook for Docker mode.

    Before the container is destroyed, this hook:
      1. Saves agent stdout to host
      2. Extracts workdir/Final.py from the container
      3. Extracts workdir/ as a tarball for forensic access
      4. Runs verify.py inside the container
      5. Returns a JSON summary
    """
    task_id = sample.metadata.get("task_id", 0)
    seq_num = sample.metadata.get("seq_num", 0)
    label = f"task{seq_num:03d}_{task_id}"

    host_out = output_dir / label
    host_out.mkdir(parents=True, exist_ok=True)

    final_py = f"{CONTAINER_WORKDIR}/workdir/Final.py"
    workdir = f"{CONTAINER_WORKDIR}/workdir"

    # 1. Save agent stdout
    agent_stdout = run_result.output if hasattr(run_result, "output") else str(run_result)
    (host_out / "agent_stdout.txt").write_text(agent_stdout, encoding="utf-8")

    # 2. Check if Final.py exists
    try:
        check = await env.exec(["test", "-f", final_py], timeout=10)
        has_final = check.returncode == 0
    except Exception:
        has_final = False

    if not has_final:
        # Agent never produced Final.py — salvage from workdir.
        try:
            ls_result = await env.exec(["ls", "-la", workdir], timeout=10)
            (host_out / "workdir_listing.txt").write_text(
                ls_result.stdout or "(empty or error)", encoding="utf-8"
            )
        except Exception:
            pass
        _salvaged = await _salvage_docker_solutions(
            env, CONTAINER_WORKDIR, host_out
        )
        return json.dumps({
            **_salvaged,
            "host_output_dir": str(host_out),
        })

    # 3. Extract Final.py from container → host
    try:
        cat_result = await env.exec(["cat", final_py], timeout=10)
        final_code = cat_result.stdout or ""
        code_bytes = len(final_code.encode("utf-8"))
        (host_out / "Final.py").write_text(final_code, encoding="utf-8")
    except Exception as e:
        return json.dumps({
            "passed": False, "code_bytes": 0,
            "error": f"Failed to extract Final.py: {e}",
        })

    # 4. Extract workdir tarball
    try:
        tar_result = await env.exec(
            ["tar", "-czf", "/tmp/workdir.tar.gz", "-C", CONTAINER_WORKDIR, "workdir"],
            timeout=30,
        )
        if tar_result.returncode == 0:
            cat_tar = await env.exec(["cat", "/tmp/workdir.tar.gz"], timeout=10)
            (host_out / "workdir.tar.gz").write_bytes(
                cat_tar.stdout.encode("latin-1") if cat_tar.stdout else b""
            )
    except Exception:
        pass  # Non-critical

    # 5. Run verify.py inside the container
    try:
        verify_result = await env.exec(
            ["python", f"{CONTAINER_WORKDIR}/verify.py", final_py],
            cwd=CONTAINER_WORKDIR,
            timeout=120,
        )
        passed = verify_result.returncode == 0
        (host_out / "verify_stdout.txt").write_text(
            verify_result.stdout or "", encoding="utf-8"
        )
        if verify_result.stderr:
            (host_out / "verify_stderr.txt").write_text(
                verify_result.stderr or "", encoding="utf-8"
            )

        if passed:
            (host_out / ".done").write_text(
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            )
            return json.dumps({
                "passed": True,
                "code_bytes": code_bytes,
                "stdout": (verify_result.stdout or "")[-500:],
                "returncode": verify_result.returncode,
                "host_output_dir": str(host_out),
            })

        # Final.py exists but failed verify — salvage from workdir.
        _salvaged = await _salvage_docker_solutions(
            env, CONTAINER_WORKDIR, host_out
        )
        if _salvaged.get("passed"):
            _salvaged["note"] = "Final.py failed verify but salvaged from workdir"
        return json.dumps({
            **_salvaged,
            "host_output_dir": str(host_out),
        })

    except Exception as e:
        # Last-ditch attempt to salvage
        try:
            _salvaged = await _salvage_docker_solutions(
                env, CONTAINER_WORKDIR, host_out
            )
            return json.dumps({
                **_salvaged,
                "host_output_dir": str(host_out),
            })
        except Exception:
            return json.dumps({
                "passed": False,
                "code_bytes": code_bytes,
                "error": str(e)[:500],
                "host_output_dir": str(host_out),
            })


# ═══════════════════════════════════════════════════════════════════════════════
# Layer 4: Single Task Runner (dispatches by mode)
# ═══════════════════════════════════════════════════════════════════════════════

def run_one_task(
    record: Dict,
    *,
    mode: str,
    framework: str,
    model_name: str,
    api_url: str,
    api_key: str,
    max_tokens: int,
    timeout: float,
    image: str,
    manifest: Dict[int, Dict],
    output_dir: Path,
    target_level: str = "hard",
    budget_tokens: int = 0,
    custom_agent_cmd: str = "",
    custom_agent_args: str = "",
    custom_agent_protocol: str = "openai",
) -> Dict:
    """
    Run a single Code Golf task through the EvalScope Agent Bridge.

    Dispatches to mode-specific environment, instruction, and post_run_hook.
    """
    task_id = record["task_id"]
    seq_num = record["seq_num"]

    # ── Mode-specific setup ────────────────────────────────────────────
    if mode == "local":
        ws_entry = manifest.get(task_id)
        if not ws_entry:
            return {
                "task_id": task_id, "seq_num": seq_num,
                "difficulty": record.get("difficulty", ""),
                "status": "error", "passed": False, "code_bytes": 0,
                "error": f"No workspace for task_id={task_id}",
                "elapsed_seconds": 0, "trace_available": False,
            }
        workspace_path = ws_entry["workspace_path"]
        env = build_local_environment(workspace_path)
        instruction = build_local_instruction(workspace_path)
        post_run_hook = local_post_run_hook

    elif mode == "docker":
        volumes = build_docker_volumes(record)
        env = build_docker_environment(image, volumes, timeout)
        target_field = f"target_{target_level}"
        target_chars = record.get(target_field, 0)
        instruction = build_docker_instruction(
            task_id, seq_num,
            target_level=target_level, target_chars=target_chars,
            budget_tokens=budget_tokens,
        )
        # Wrap docker hook to inject output_dir
        async def _docker_hook(e, rr, s):
            return await docker_post_run_hook(e, rr, s, output_dir)
        post_run_hook = _docker_hook

    else:
        raise ValueError(f"Unknown mode: {mode}")

    # ── Fix codex output-file path for local Windows vs Docker ───────
    if framework == "codex":
        try:
            import evalscope.agent.external.runners.codex as _cx
            if mode == "docker":
                # Linux container — use original /tmp/ path
                _cx._CODEX_OUTPUT_FILE = getattr(
                    _cx, '_CODEX_OUTPUT_FILE_ORIG',
                    '/tmp/evalscope-codex-last.txt'
                )
            elif sys.platform == 'win32':
                # Local Windows — use host temp dir (codex.exe is
                # native and cannot write to MSYS /tmp/)
                import tempfile as _tf
                _cx._CODEX_OUTPUT_FILE = _tf.mkdtemp(
                    prefix='evalscope-codex-output-'
                ).replace('\\', '/') + '/codex-last.txt'
        except Exception:
            pass

    # ── Build agent config ─────────────────────────────────────────────
    agent_kwargs: Dict[str, Any] = {"auto_install": False}
    # Per-agent extra args / settings:
    if framework == "codex":
        # codex 0.145+ refuses to run outside a trusted (git) directory.
        agent_kwargs["extra_args"] = ["--skip-git-repo-check"]
    elif framework == "hermes":
        agent_kwargs["toolsets"] = "terminal"
    elif framework == "custom":
        agent_kwargs["cmd"] = custom_agent_cmd
        if custom_agent_args:
            agent_kwargs["extra_args"] = custom_agent_args.split()
        agent_kwargs["protocol"] = custom_agent_protocol

    agent_config = ExternalAgentConfig(
        framework=framework,
        environment=mode,
        timeout=timeout,
        kwargs=agent_kwargs,
    )

    # ── Build model ────────────────────────────────────────────────────
    # ── Build model (wrap with BudgetModel for hard cutoff) ──────────
    _raw_model = make_model(model_name, api_url, api_key, max_tokens=max_tokens)
    if budget_tokens > 0:
        model = BudgetModel(_raw_model, budget_tokens)
    else:
        model = _raw_model

    # ── Build sample ───────────────────────────────────────────────────
    sample = Sample(
        input=[{"role": "user", "content": instruction}],
        target="",
        metadata={
            "task_id": task_id,
            "seq_num": seq_num,
            "difficulty": record.get("difficulty", ""),
        },
    )

    # ── Run ────────────────────────────────────────────────────────────
    t_start = time.time()
    try:
        result = run_external_agent(
            config=agent_config,
            model=model,
            sample=sample,
            environment_override=env,
            instruction_override=instruction,
            post_run_hook=post_run_hook,
        )
        elapsed = time.time() - t_start

        # Extract the hook's JSON string from EvalScope's ModelOutput wrapper.
        if hasattr(result.output, 'choices') and result.output.choices:
            raw_output = result.output.choices[0].message.content
        else:
            raw_output = str(result.output)

        try:
            hook_result = json.loads(raw_output)
        except (json.JSONDecodeError, TypeError):
            hook_result = {
                "passed": False,
                "error": f"Unparseable output: {str(raw_output)[:200]}",
            }

        # ── Extract Agent trace & messages for later analysis ─────────
        trace_dict = None
        if result.trace is not None:
            try:
                trace_dict = result.trace.model_dump()
            except Exception:
                trace_dict = None

        messages_list = None
        if result.messages is not None:
            try:
                messages_list = [
                    m.model_dump() if hasattr(m, 'model_dump') else m
                    for m in result.messages
                ]
            except Exception:
                messages_list = None

        # ── Extract token usage from trace (fall back to BudgetModel) ──
        prompt_tokens = 0
        completion_tokens = 0
        total_tokens = 0
        budget_exceeded = False
        if result.trace is not None and result.trace.total_usage is not None:
            usage = result.trace.total_usage
            prompt_tokens = usage.input_tokens
            completion_tokens = usage.output_tokens
            total_tokens = usage.total_tokens
        # BudgetModel tracks usage even for calls that didn't make it
        # into the trace (e.g. the call that exceeded budget).
        if isinstance(model, BudgetModel):
            prompt_tokens = max(prompt_tokens, model.prompt_tokens)
            completion_tokens = max(completion_tokens, model.completion_tokens)
            total_tokens = max(total_tokens, model.total_tokens)
            budget_exceeded = model.exceeded
        cost_usd = _estimate_cost(model_name, prompt_tokens, completion_tokens)

        return {
            "task_id": task_id,
            "seq_num": seq_num,
            "difficulty": record.get("difficulty", ""),
            "status": "ok",
            "passed": hook_result.get("passed", False),
            "code_bytes": hook_result.get("code_bytes", 0),
            "error": hook_result.get("error", ""),
            "elapsed_seconds": elapsed,
            "trace_available": result.trace is not None,
            # Token / cost
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
            "cost_usd": cost_usd,
            "budget_tokens": budget_tokens,
            "budget_exceeded": budget_exceeded,
            # Raw analysis data — saved to disk by caller
            "_trace": trace_dict,
            "_messages": messages_list,
        }

    except Exception as e:
        elapsed = time.time() - t_start
        # Try to recover token counts from BudgetModel if available
        _p, _c, _t, _exceeded = 0, 0, 0, False
        if isinstance(model, BudgetModel):
            _p, _c, _t = model.prompt_tokens, model.completion_tokens, model.total_tokens
            _exceeded = model.exceeded
        return {
            "task_id": task_id,
            "seq_num": seq_num,
            "difficulty": record.get("difficulty", ""),
            "status": "error",
            "passed": False,
            "code_bytes": 0,
            "error": str(e)[:500],
            "elapsed_seconds": elapsed,
            "trace_available": False,
            "prompt_tokens": _p,
            "completion_tokens": _c,
            "total_tokens": _t,
            "cost_usd": _estimate_cost(model_name, _p, _c),
            "budget_tokens": budget_tokens,
            "budget_exceeded": _exceeded,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# Layer 5: Summary & Reporting
# ═══════════════════════════════════════════════════════════════════════════════

def print_header(mode: str, framework: str, model_name: str, api_url: str,
                 image: str, n_tasks: int, timeout: float,
                 target_level: str = "hard", budget_tokens: int = 0) -> None:
    """Print the run configuration header."""
    _target_labels = {"easy": "Q50 (median)", "medium": "Q25 (quartile)", "hard": "Best (optimal)"}
    print("=" * 70)
    print("  Code Golf Benchmark — EvalScope Agent Bridge")
    print(f"  Start:       {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Mode:        {mode}")
    print(f"  Agent:       {framework}")
    print(f"  Target:      {target_level} [{_target_labels.get(target_level, target_level)}]")
    if budget_tokens > 0:
        _est = _estimate_cost(model_name, budget_tokens, 0)
        print(f"  Budget:      {budget_tokens:,} tokens (~${_est:.4f})")
    else:
        print(f"  Budget:      unlimited")
    print(f"  Model:       {model_name}")
    print(f"  API:         {api_url}")
    if mode == "docker":
        print(f"  Image:       {image}")
    print(f"  Tasks:       {n_tasks}")
    print(f"  Timeout:     {timeout}s ({timeout / 3600:.0f}h)")
    print("=" * 70)


def print_summary(results: List[Dict], total_elapsed: float,
                 budget_tokens: int = 0) -> None:
    """Print the results summary with difficulty breakdown and token usage."""
    n_passed = sum(1 for r in results if r.get("passed"))
    n_failed = sum(1 for r in results if r["status"] == "ok" and not r.get("passed"))
    n_error = sum(1 for r in results if r["status"] != "ok")
    total_bytes = sum(r.get("code_bytes", 0) for r in results if r.get("passed"))

    # Token / cost aggregate
    total_prompt = sum(r.get("prompt_tokens", 0) for r in results)
    total_completion = sum(r.get("completion_tokens", 0) for r in results)
    total_all = sum(r.get("total_tokens", 0) for r in results)
    total_cost = sum(r.get("cost_usd", 0.0) for r in results)
    n_over_budget = sum(1 for r in results if r.get("budget_exceeded", False))

    print(f"\n{'=' * 70}")
    print(f"  COMPLETE")
    print(f"  End:       {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  Elapsed:   {total_elapsed / 3600:.1f}h")
    print(f"  Passed:    {n_passed}/{len(results)}")
    print(f"  Failed:    {n_failed}/{len(results)}")
    print(f"  Error:     {n_error}/{len(results)}")
    if n_passed > 0:
        print(f"  Total bytes: {total_bytes} (avg {total_bytes / n_passed:.0f})")

    # Token summary
    if total_all > 0:
        print(f"\n  ── Token Usage ──")
        print(f"  Prompt:         {total_prompt:>12,} tokens")
        print(f"  Completion:     {total_completion:>12,} tokens")
        print(f"  Total:          {total_all:>12,} tokens")
        print(f"  Est. cost:      ${total_cost:>11.4f}")
        if budget_tokens > 0:
            print(f"  Budget:         {budget_tokens:>12,} tokens  "
                  f"({n_over_budget} tasks over budget)")
        if n_passed > 0:
            avg_tok = total_all / len(results)
            print(f"  Avg / task:     {avg_tok:>12,.0f} tokens")

    print(f"{'=' * 70}")

    # Difficulty breakdown
    diff_stats: Dict[str, Dict] = {}
    for r in results:
        d = r.get("difficulty", "unknown")
        if d not in diff_stats:
            diff_stats[d] = {"total": 0, "passed": 0, "bytes": 0}
        diff_stats[d]["total"] += 1
        if r.get("passed"):
            diff_stats[d]["passed"] += 1
            diff_stats[d]["bytes"] += r.get("code_bytes", 0)

    if diff_stats:
        print(f"\n{'─' * 50}")
        print(f"  By Difficulty")
        print(f"{'─' * 50}")
        for d, s in sorted(diff_stats.items()):
            rate = s["passed"] / s["total"] * 100 if s["total"] > 0 else 0
            avg_b = s["bytes"] / s["passed"] if s["passed"] > 0 else 0
            print(f"  {d:10s}: {s['passed']:2d}/{s['total']:2d} "
                  f"({rate:.0f}%)  avg {avg_b:.0f}B")


def save_summary(results: List[Dict], args: argparse.Namespace,
                 total_elapsed: float, output_dir: Path) -> None:
    """Save results as structured JSON."""
    n_passed = sum(1 for r in results if r.get("passed"))
    n_failed = sum(1 for r in results if r["status"] == "ok" and not r.get("passed"))
    n_error = sum(1 for r in results if r["status"] != "ok")

    diff_stats: Dict[str, Dict] = {}
    for r in results:
        d = r.get("difficulty", "unknown")
        if d not in diff_stats:
            diff_stats[d] = {"total": 0, "passed": 0, "bytes": 0}
        diff_stats[d]["total"] += 1
        if r.get("passed"):
            diff_stats[d]["passed"] += 1
            diff_stats[d]["bytes"] += r.get("code_bytes", 0)

    total_prompt = sum(r.get("prompt_tokens", 0) for r in results)
    total_completion = sum(r.get("completion_tokens", 0) for r in results)
    total_all = sum(r.get("total_tokens", 0) for r in results)
    total_cost = sum(r.get("cost_usd", 0.0) for r in results)

    summary = {
        "mode": args.mode,
        "framework": args.agent,
        "model": args.model,
        "api_url": args.api_url,
        "timeout": args.timeout,
        "budget_tokens": getattr(args, "budget", 0),
        "total": len(results),
        "passed": n_passed,
        "failed": n_failed,
        "error": n_error,
        "total_elapsed_s": total_elapsed,
        "token_usage": {
            "prompt_tokens": total_prompt,
            "completion_tokens": total_completion,
            "total_tokens": total_all,
            "estimated_cost_usd": total_cost,
        },
        "by_difficulty": diff_stats,
        "results": results,
    }
    if args.mode == "docker":
        summary["image"] = args.image

    summary_path = output_dir / f"summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"\nSummary: {summary_path}")


# ═══════════════════════════════════════════════════════════════════════════════
# Layer 5: Main Entry Point
# ═══════════════════════════════════════════════════════════════════════════════

# ── Windows: dynamic registry for custom agent binary → .cmd mapping ──
_EXTRA_WIN_FIX: Dict[str, str] = {}


def _register_win_cmd(binary_name: str) -> None:
    """Register a custom agent binary for Windows .cmd resolution.

    Call after argument parsing to let ``--agent custom --agent-cmd``
    work on Windows where ``CreateProcess`` does not resolve PATHEXT.
    """
    if sys.platform == 'win32' and binary_name:
        # Guess the extension: .cmd for npm-installed CLIs, .exe for others.
        # The user can override by passing the extension explicitly.
        if not binary_name.endswith(('.cmd', '.exe', '.bat')):
            # Try .cmd (npm-style); the patched exec will fall back to
            # the original name if the extension isn't needed.
            _EXTRA_WIN_FIX[binary_name] = binary_name + '.cmd'
        else:
            _EXTRA_WIN_FIX[binary_name] = binary_name


def _inject_thinking_config(agent: str = "") -> None:
    """Enable DeepSeek V4 thinking mode for OpenAI-native Agent paths.

    DeepSeek V4 thinking mode requires ``reasoning_content`` to be
    preserved in multi-turn conversation history.  This works natively
    with the OpenAI Chat Completions / Responses API paths (codex,
    opencode, hermes), but NOT with the Anthropic Messages path
    (claude-code, gemini-cli) — the Anthropic protocol translation strips
    reasoning, causing DeepSeek to reject subsequent turns with a 400
    error.

    We only inject ``extra_body={\"thinking\": {\"type\": \"enabled\"}}``
    for OpenAI-native config builders.  Anthropic-path builders are left
    untouched so claude-code can run normally (without CoT).
    """
    # Agents that use OpenAI-native protocols (safe for thinking mode)
    _openai_native_agents = {"codex", "opencode", "hermes"}
    # Anthropic-native agents: claude-code, gemini-cli
    # Thinking mode IS injected, but multi-turn reasoning preservation
    # depends on whether DeepSeek requires reasoning_content in history.
    _is_anthropic = agent and agent not in _openai_native_agents

    try:
        from evalscope.agent.external.bridge import server as _bridge_svr

        # Patch ALL config builders (including Anthropic path).
        for _fn_name in ('_build_generate_config',
                         '_build_openai_generate_config',
                         '_build_responses_generate_config'):
            _fn = getattr(_bridge_svr, _fn_name, None)
            if _fn is None:
                continue

            def _make_patched(orig_fn):
                def _patched(body):
                    cfg = orig_fn(body)
                    if cfg.extra_body is None:
                        cfg.extra_body = {}
                    if 'thinking' not in cfg.extra_body:
                        cfg.extra_body['thinking'] = {'type': 'enabled'}
                    return cfg
                return _patched

            setattr(_bridge_svr, _fn_name, _make_patched(_fn))

        print("[INFO] DeepSeek thinking mode injection active "
              "(extra_body={'thinking': {'type': 'enabled'}})")

        if _is_anthropic:
            print("[WARN] Agent uses Anthropic protocol — thinking is enabled "
                  "but multi-turn CoT may cause DeepSeek 400 errors if "
                  "reasoning_content cannot be preserved in the "
                  "Anthropic ↔ OpenAI round-trip. If the run crashes "
                  "after step 1, switch to --agent codex.")

        # ── Diagnostic: log whether DeepSeek actually returns reasoning ──
        _diag_state = {'enabled': True}

        # ── Fix: preserve reasoning in recorded messages ────────────
        # BridgeTraceRecorder._build_assistant_message uses .text which
        # drops ContentReasoning blocks.  Patch it to copy the full
        # content list (including reasoning) into the recorded message.
        from evalscope.agent.external.bridge.trace_recorder import (
            BridgeTraceRecorder as _BTR,
        )
        _orig_build_msg = _BTR._build_assistant_message

        @staticmethod
        def _patched_build_msg(output):
            msg = _orig_build_msg(output)
            if output.choices:
                src = output.message
                src_content = getattr(src, 'content', None)
                if isinstance(src_content, list):
                    # Preserve the full content list (with reasoning blocks)
                    # instead of the stripped .text version.
                    msg.content = list(src_content)
            return msg

        _BTR._build_assistant_message = _patched_build_msg

        import evalscope.models.openai_compatible as _oai_mod
        _orig_collect = _oai_mod.collect_stream_response

        def _diag_collect(response_stream, request_start=None):
            result, ttft = _orig_collect(response_stream, request_start)
            if _diag_state['enabled'] and result.choices:
                msg = result.choices[0].message
                rc = getattr(msg, 'reasoning_content', None)
                if rc:
                    print(f"[DIAG] DeepSeek returned reasoning_content "
                          f"({len(rc)} chars) — CoT IS available")
                    _diag_state['enabled'] = False
            return result, ttft

        _oai_mod.collect_stream_response = _diag_collect

        if hasattr(_oai_mod, 'async_collect_stream_response'):
            _orig_async_collect = _oai_mod.async_collect_stream_response

            async def _diag_async_collect(response_stream, request_start=None):
                result, ttft = await _orig_async_collect(response_stream, request_start)
                if _diag_state['enabled'] and result.choices:
                    msg = result.choices[0].message
                    rc = getattr(msg, 'reasoning_content', None)
                    if rc:
                        print(f"[DIAG] DeepSeek returned reasoning_content "
                              f"({len(rc)} chars) — CoT IS available")
                    else:
                        print("[DIAG] DeepSeek did NOT return reasoning_content")
                    _diag_state['enabled'] = False
                return result, ttft

            _oai_mod.async_collect_stream_response = _diag_async_collect

    except Exception:
        print("[WARN] DeepSeek thinking mode injection FAILED.")


def _suppress_bridge_reset() -> None:
    """Suppress aiohttp ClientConnectionResetError noise from the bridge.

    This error happens at two sites in EvalScope 1.9.1:

    1. ``_respond_streaming_responses`` line 547 — inside the try/except,
       caught and logged via ``_log_upstream_failure``.
    2. ``_respond_streaming_responses`` line 569 (``write_eof``) —
       **outside** the try/except, propagates to aiohttp's
       ``_handle_request`` which logs a full ERROR traceback.

    Patch ①: downgrade ``ClientConnectionResetError`` in ``_log_upstream_failure``.
    Patch ②: wrap each streaming handler to catch the error at ``write_eof``.
    """
    try:
        from aiohttp import ClientConnectionResetError
        from evalscope.agent.external.bridge import server as _bridge_svr
        from evalscope.utils.logger import get_logger as _get_log

        _bridge_log = _get_log()
        _svr_cls = _bridge_svr.ModelProxyServer

        # — Patch ①: _log_upstream_failure (catches line 547 errors) ——
        _orig_log_failure = _bridge_svr._log_upstream_failure

        def _patched_log_failure(session, exc, *, mode):
            if isinstance(exc, ClientConnectionResetError):
                _bridge_log.debug(
                    "bridge[%s/%s]: agent closed streaming connection early "
                    "(benign)",
                    getattr(session, 'framework', '?'),
                    getattr(session, 'trial_id', '?')[:8],
                )
                return
            return _orig_log_failure(session, exc, mode=mode)

        _bridge_svr._log_upstream_failure = _patched_log_failure

        # — Patch ②: wrap streaming handlers (catches line 569 write_eof) —
        for _method_name in (
            '_respond_streaming',
            '_respond_streaming_responses',
            '_respond_streaming_openai',
            '_respond_streaming_gemini',
        ):
            _orig = getattr(_svr_cls, _method_name, None)
            if _orig is None:
                continue

            from aiohttp import web as _aiohttp_web

            async def _patched(*args, _orig=_orig, _method=_method_name,
                               **kwargs):
                try:
                    return await _orig(*args, **kwargs)
                except ClientConnectionResetError:
                    _bridge_log.debug(
                        "bridge[%s]: streaming connection reset at write_eof "
                        "(benign)", _method
                    )
                    return _aiohttp_web.Response(status=200, text="")

            setattr(_svr_cls, _method_name, _patched)

    except Exception:
        pass


def _patch_windows_subprocess() -> None:
    """
    Windows workarounds for EvalScope's Agent Bridge.

    1. ``asyncio.create_subprocess_exec`` (and the underlying
       ``CreateProcess`` API) does **not** resolve PATHEXT extensions
       (.cmd, .bat).  EvalScope hardcodes ``claude`` / ``codex`` (no
       extension), so we monkey-patch ``LocalAgentEnvironment.exec`` to
       rewrite ``claude`` → ``claude.cmd`` and ``codex`` → ``codex.cmd``.

    2. Claude Code reads ``settings.json`` from the user's real home
       directory (via ``USERPROFILE`` on Windows, not ``HOME``).  If that
       file contains ``env.ANTHROPIC_BASE_URL`` / ``env.ANTHROPIC_AUTH_TOKEN``,
       those values **override** the bridge's env vars and the CLI
       bypasses the bridge entirely — agent runs fine (uses user's own
       API key) but the trace is empty.

       We block this by clearing ``USERPROFILE`` from the inherited
       environment, forcing Claude Code to use EvalScope's temp ``HOME``
       (which has no ``settings.json``).  ``APPDATA`` and ``LOCALAPPDATA``
       are also cleared for the same reason.

    The ``_EXTRA_WIN_FIX`` module-level dict allows callers to register
    additional command→extension mappings at runtime (e.g. for
    ``--agent custom --agent-cmd my-agent``).
    """
    if sys.platform != 'win32':
        return

    from evalscope.agent.environments.local import LocalAgentEnvironment

    _original_exec = LocalAgentEnvironment.exec

    _FIX_MAP = {
        'claude': 'claude.cmd', 'codex': 'codex.cmd',
        'gemini': 'gemini.cmd', 'opencode': 'opencode.cmd',
        'hermes': 'hermes.exe',
    }

    async def _patched_exec(self, cmd, **kwargs):
        # Fix 1: resolve .cmd extension for CreateProcess.
        # Checks static FIX_MAP first, then the dynamic registry (custom agent).
        if cmd and cmd[0]:
            _resolved = _FIX_MAP.get(cmd[0]) or _EXTRA_WIN_FIX.get(cmd[0])
            if _resolved:
                cmd = [_resolved] + list(cmd[1:])
        # Fix 2: redirect Windows home env vars to EvalScope's temp
        #        HOME so agent CLIs cannot read the real
        #        ~/.claude/settings.json (which may contain
        #        ANTHROPIC_BASE_URL that bypasses the bridge).
        #        Setting them to empty crashes agents on startup;
        #        pointing them at the temp HOME keeps it happy.
        env_override = kwargs.get('env')
        if env_override is not None:
            temp_home = env_override.get('HOME', '')
            if temp_home:
                for _key in ('USERPROFILE', 'APPDATA', 'LOCALAPPDATA'):
                    if _key not in env_override:
                        env_override[_key] = temp_home
        return await _original_exec(self, cmd, **kwargs)

    LocalAgentEnvironment.exec = _patched_exec

    # Fix 3: CodexRunner probes with ``bash -c 'command -v codex && ...'``.
    #        On Windows, ``command -v codex`` finds the npm shell-script
    #        wrapper which calls ``exec node ...``, but ``node`` is not in
    #        bash's PATH.  Using ``codex.cmd`` avoids the shell-script
    #        wrapper and runs the Windows-native launcher directly.
    try:
        import evalscope.agent.external.runners.codex as _codex_mod
        CodexRunner = _codex_mod.CodexRunner

        # --- Probe fix ---
        async def _win_codex_present(self, env):
            # Docker containers run Linux — use the original bash probe.
            # Local Windows needs ``codex.cmd`` (CreateProcess limitation).
            env_name = getattr(env, 'name', '')
            if env_name == 'docker' or env_name == 'enclave':
                probe = await env.exec(
                    ['bash', '-c', 'command -v codex && codex --version']
                )
            else:
                probe = await env.exec(['codex.cmd', '--version'])
            return probe.returncode == 0

        CodexRunner._codex_present = _win_codex_present

        # --- Output-file path: defer to runtime in run_one_task ---
        # 1.9.1 hardcodes ``/tmp/evalscope-codex-last.txt``.
        # - Local Windows: codex.exe cannot write to MSYS ``/tmp/``.
        # - Docker Linux:   ``/tmp/`` is valid inside the container.
        # We save the original and let ``run_one_task`` choose.
        import os as _os
        _codex_mod._CODEX_OUTPUT_FILE_ORIG = _codex_mod._CODEX_OUTPUT_FILE
        if not _os.path.isdir('/tmp'):
            # Pure Windows — pre-set a Windows temp path for local mode.
            import tempfile as _tempfile
            _win_tmp = _tempfile.mkdtemp(prefix='evalscope-codex-output-')
            _codex_mod._CODEX_OUTPUT_FILE = (
                _win_tmp.replace('\\', '/') + '/codex-last.txt'
            )
            _os.makedirs(_os.path.dirname(_codex_mod._CODEX_OUTPUT_FILE), exist_ok=True)
        # If /tmp exists (MSYS or WSL), keep the original — Docker
        # mode will use it correctly inside the Linux container.

    except ImportError:
        pass

    # Fix 4: GeminiCliRunner and OpenCodeRunner probes also use bash
    #        on Windows; same PATHEXT issue as CodexRunner.
    for _mod_name, _runner_attr, _probe_attr, _cmd_name in [
        ('evalscope.agent.external.runners.gemini_cli', 'GeminiCliRunner',
         '_gemini_present', 'gemini.cmd'),
        ('evalscope.agent.external.runners.opencode', 'OpenCodeRunner',
         '_opencode_present', 'opencode.cmd'),
        ('evalscope.agent.external.runners.hermes', 'HermesRunner',
         '_hermes_present', 'hermes.exe'),
    ]:
        try:
            _mod = importlib.import_module(_mod_name)
            _RunnerCls = getattr(_mod, _runner_attr)
            _orig_probe = getattr(_RunnerCls, _probe_attr)

            async def _make_win_probe(self, env, *, _orig=_orig_probe,
                                      _cmd=_cmd_name):
                env_name = getattr(env, 'name', '')
                if env_name in ('docker', 'enclave'):
                    return await _orig(self, env)
                probe = await env.exec([_cmd, '--version'])
                return probe.returncode == 0

            setattr(_RunnerCls, _probe_attr, _make_win_probe)
        except ImportError:
            pass

    try:
        from evalscope.utils.logger import get_logger
        get_logger().info(
            'Windows: patched LocalAgentEnvironment.exec (.cmd extensions, '
            'USERPROFILE/APPDATA stripped from bridge subprocess env)'
        )
    except Exception:
        pass


def _build_agentic_cot(trace_dict: Optional[Dict], messages_list: Optional[List],
                       output_dir: Path, label: str) -> Optional[str]:
    """Build a detailed human-readable Agentic Chain-of-Thought log.

    Merges trace events (timing, tokens, tool calls) with messages
    (thinking text, tool outputs, code) to produce a rich chronological
    log with code evolution, verification results, and running stats.
    """
    import re

    if not trace_dict or not messages_list:
        return None

    events = trace_dict.get("events", [])
    if not events:
        return None

    # ── Parse messages ───────────────────────────────────────────────
    tool_results: Dict[str, str] = {}
    assistant_msgs: list = []
    for m in messages_list:
        if not isinstance(m, dict):
            continue
        role = m.get("role", "")
        if role == "tool":
            tc_id = m.get("tool_call_id", "")
            content = m.get("content", "")
            if isinstance(content, str):
                tool_results[tc_id] = content
            elif isinstance(content, list):
                tool_results[tc_id] = "\n".join(
                    c.get("text", str(c)) for c in content
                    if isinstance(c, dict) and c.get("type") == "text"
                )
        elif role == "assistant":
            assistant_msgs.append(m)

    # ── Categorize events ────────────────────────────────────────────
    step_models = [e for e in events if e.get("type") == "model_generate"]
    step_tool_calls: Dict[int, list] = {}
    step_tool_results: Dict[int, list] = {}
    for e in events:
        s = e.get("step", 0)
        t = e.get("type", "")
        if t == "tool_call":
            step_tool_calls.setdefault(s, []).append(e)
        elif t == "tool_result":
            step_tool_results.setdefault(s, []).append(e)

    # ── Extract code versions and verify runs ────────────────────────
    code_versions: list = []  # [(filename, byte_count, passed)]
    verify_runs: list = []    # [(step, passed, summary)]

    for step_i, model_ev in enumerate(step_models):
        s = model_ev.get("step", 0)
        # Check tool calls for verify runs
        for tc in step_tool_calls.get(s, []):
            name = tc.get("payload", {}).get("name", "")
            args = tc.get("payload", {}).get("arguments", {})
            tc_id = tc.get("payload", {}).get("id", "")
            # Track code writes
            if name == "Write" and "file_path" in args:
                fpath = str(args.get("file_path", ""))
                if fpath.endswith(".py") and "workdir" in fpath:
                    fname = fpath.split("/")[-1]
                    code = str(args.get("content", ""))
                    cb = len(code.encode("utf-8"))
                    code_versions.append({
                        "step": step_i + 1, "file": fname,
                        "bytes": cb, "code": code,
                    })
            # Track verify runs
            if name == "Bash" and "verify.py" in str(args.get("command", "")):
                result = tool_results.get(tc_id, "")
                # Passed if the total line shows 0 failed, or exit code 0
                _pass = bool(re.search(r'TOTAL:.*?0\s*failed', result))
                verify_runs.append((step_i + 1, _pass, result))

    # ── Render CoT ──────────────────────────────────────────────────
    lines: list = []
    lines.append("═" * 78)
    lines.append(f"  Agentic Chain-of-Thought — {label}")
    lines.append(f"  Framework: {trace_dict.get('framework', '?')}  "
                 f"Environment: {trace_dict.get('environment', '?')}")
    lines.append("═" * 78)

    # ── Initial context (system prompts, agent capabilities) ──────
    for m in messages_list:
        if not isinstance(m, dict):
            continue
        role = m.get("role", "")
        if role in ("user", "system"):
            content = m.get("content", "")
            if isinstance(content, str) and len(content) > 20:
                lines.append(f"\n  📋 INITIAL CONTEXT ({role}, {len(content)} chars):")
                lines.append(f"  {'─' * 60}")
                for tl in content.split("\n"):
                    lines.append(f"  │ {tl}")
                lines.append(f"  {'─' * 60}")

    running_tokens = 0
    step_idx = 0
    last_verify_pass = False

    for model_ev in step_models:
        s = model_ev.get("step", 0)
        tokens = (model_ev.get("token_usage") or {})
        tok_in = tokens.get("input", 0)
        tok_out = tokens.get("output", 0)
        tok_total = tokens.get("total", tok_in + tok_out)
        lat = model_ev.get("latency_ms") or 0
        running_tokens += tok_total

        # ── Step header ──────────────────────────────────────────
        lines.append(f"\n{'━' * 78}")
        lines.append(
            f"  STEP {step_idx + 1:02d}  "
            f"┃  tokens: {tok_in:>7,} → {tok_out:>6,} = {tok_total:>8,}  "
            f"┃  Σ tokens: {running_tokens:>9,}  "
            f"┃  {lat / 1000:>6.1f}s"
        )
        lines.append(f"{'━' * 78}")

        # ── Thinking ─────────────────────────────────────────────
        if step_idx < len(assistant_msgs):
            msg = assistant_msgs[step_idx]
            text = msg.get("content", "")
            if isinstance(text, list):
                parts = []
                for b in text:
                    if isinstance(b, dict):
                        if b.get("type") == "reasoning":
                            parts.append(f"[💭REASONING {len(b.get('reasoning',''))} chars]\n{b.get('reasoning','')}")
                        elif b.get("type") == "text":
                            parts.append(b.get("text", ""))
                text = "\n".join(parts)
            if text and text.strip() and len(text.strip()) > 3:
                lines.append(f"\n  💭 THINKING ({len(text)} chars):")
                lines.append(f"  {'─' * 60}")
                for tl in text.split("\n"):
                    lines.append(f"  │ {tl}")
                lines.append(f"  {'─' * 60}")

        # ── Tool calls ────────────────────────────────────────────
        tcs = step_tool_calls.get(s, [])
        trs = step_tool_results.get(s, [])
        if tcs:
            lines.append(f"\n  🔧 ACTIONS ({len(tcs)} tool calls):")
            for tc in tcs:
                name = tc.get("payload", {}).get("name", "?")
                args = tc.get("payload", {}).get("arguments", {})
                tc_id = tc.get("payload", {}).get("id", "")
                # Format args based on tool type
                if name == "Write" and isinstance(args, dict):
                    fpath = args.get("file_path", "?")
                    code = args.get("content", "")
                    cb = len(code.encode("utf-8")) if code else 0
                    desc = f"{fpath} ({cb}B)"
                elif name == "Read" and isinstance(args, dict):
                    desc = args.get("file_path", "?")
                elif name == "Bash" and isinstance(args, dict):
                    cmd = args.get("command", "")
                    desc = cmd[:100] + ("..." if len(cmd) > 100 else "")
                else:
                    desc = ", ".join(f"{k}={str(v)[:60]!r}" for k, v in args.items()) if isinstance(args, dict) else str(args)[:120]
                lines.append(f"  ├─ {name}: {desc}")

                # Tool result (expanded — show up to 2000 chars for verify/log outputs)
                if tc_id and tc_id in tool_results:
                    tr = tool_results[tc_id]
                    if tr:
                        lines.append(f"  │  └─ Output ({len(tr)} chars):")
                        for rl in tr.split("\n"):
                            lines.append(f"  │     {rl}")
                    else:
                        lines.append(f"  │  └─ (empty)")

        step_idx += 1

    # ── Code Evolution Timeline ─────────────────────────────────────
    if code_versions:
        lines.append(f"\n\n{'═' * 78}")
        lines.append(f"  📝 CODE EVOLUTION ({len(code_versions)} versions)")
        lines.append(f"{'═' * 78}")
        lines.append(f"  {'Step':>5}  {'File':>20}  {'Bytes':>6}  {'Code (first 100 chars)':<}")
        lines.append(f"  {'─' * 5}  {'─' * 20}  {'─' * 6}  {'─' * 40}")
        for cv in code_versions:
            code_preview = cv["code"].replace("\n", "\\n")[:100]
            lines.append(f"  {cv['step']:>5}  {cv['file']:>20}  {cv['bytes']:>6}  {code_preview}")

    # ── Verification Timeline ───────────────────────────────────────
    if verify_runs:
        lines.append(f"\n\n{'═' * 78}")
        lines.append(f"  ✅ VERIFICATION LOG ({len(verify_runs)} runs)")
        lines.append(f"{'═' * 78}")
        for v_step, v_passed, v_output in verify_runs:
            status = "✅ PASS" if v_passed else "❌ FAIL"
            # Extract key stats
            code_len = re.search(r'Code length:\s*(\d+)\s*chars', v_output)
            phase1 = re.search(r'gen.*?(\d+)\s*passed.*?(\d+)\s*failed', v_output, re.DOTALL)
            phase2 = re.search(r'arc-gen.*?(\d+)\s*passed.*?(\d+)\s*failed', v_output, re.DOTALL)
            total_line = re.search(r'TOTAL:\s*(\d+)\s*passed.*?(\d+)\s*failed', v_output)

            stats = []
            if code_len:
                stats.append(f"code={code_len.group(1)} chars")
            if phase1:
                stats.append(f"gen: {phase1.group(1)}P/{phase1.group(2)}F")
            if phase2:
                stats.append(f"arc-gen: {phase2.group(1)}P/{phase2.group(2)}F")
            if total_line:
                stats.append(f"total: {total_line.group(1)}P/{total_line.group(2)}F")

            lines.append(f"  Step {v_step:02d}  {status}  {' | '.join(stats)}")

    # ── Final Summary ───────────────────────────────────────────────
    total_usage = trace_dict.get("total_usage") or {}
    total_tokens = total_usage.get("total_tokens", running_tokens)
    budget = trace_dict.get("total_usage", {})
    lines.append(f"\n\n{'═' * 78}")
    lines.append(f"  EXECUTION SUMMARY")
    lines.append(f"{'═' * 78}")
    lines.append(f"  Framework:    {trace_dict.get('framework', '?')}")
    lines.append(f"  Environment:  {trace_dict.get('environment', '?')}")
    lines.append(f"  Total steps:  {step_idx}")
    lines.append(f"  Code vers:    {len(code_versions)} written, "
                 f"{sum(1 for cv in code_versions if cv['bytes'] > 0)} non-empty")
    lines.append(f"  Verify runs:  {len(verify_runs)}")
    final_verify = verify_runs[-1] if verify_runs else None
    if final_verify:
        lines.append(f"  Final result: {'✅ PASS' if final_verify[1] else '❌ FAIL'}")
    lines.append(f"  Input tokens:  {total_usage.get('input_tokens', 0):,}")
    lines.append(f"  Output tokens: {total_usage.get('output_tokens', 0):,}")
    lines.append(f"  Total tokens:  {total_usage.get('total_tokens', running_tokens):,}")
    lines.append(f"{'═' * 78}")

    cot_text = "\n".join(lines)

    task_dir = output_dir / label
    task_dir.mkdir(parents=True, exist_ok=True)
    cot_path = task_dir / "cot.txt"
    cot_path.write_text(cot_text, encoding="utf-8")
    return str(cot_path)


def _save_task_artifacts(result: Dict, label: str, output_dir: Path) -> None:
    """Save per-task AgentTrace, messages, and Agentic CoT to disk.

    Writes per task:
      - ``<label>/trace.json``   — structured AgentTrace (step-by-step events)
      - ``<label>/messages.json`` — full conversation transcript
      - ``<label>/cot.txt``      — human-readable Agentic Chain-of-Thought
    """
    trace = result.get("_trace")
    messages = result.get("_messages")

    # Build and save the human-readable CoT log (cot.txt).
    _build_agentic_cot(trace, messages, output_dir, label)

    task_dir = output_dir / label
    task_dir.mkdir(parents=True, exist_ok=True)

    if trace:
        try:
            trace_path = task_dir / "trace.json"
            with open(trace_path, "w", encoding="utf-8") as f:
                json.dump(trace, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    if messages:
        try:
            msg_path = task_dir / "messages.json"
            with open(msg_path, "w", encoding="utf-8") as f:
                json.dump(messages, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


def main():
    parser = argparse.ArgumentParser(
        description="Code Golf Benchmark — EvalScope Agent Bridge (Unified Runner)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run.py --mode local --limit 3
  python run.py --mode local --agent codex --all
  python run.py --mode docker --limit 3 --dry-run
  python run.py --mode docker --agent codex --model deepseek-v3 --all
  python run.py --mode docker --agent gemini-cli --limit 3
  python run.py --mode local --tasks 256,214,329
  python run.py --mode local --difficulty 困难 --limit 10
  EVALSCOPE_API_KEY=sk-xxx python run.py --mode local --all
        """,
    )

    # ── Mode & Agent ────────────────────────────────────────────────────
    parser.add_argument(
        "--mode", type=str, required=True,
        choices=["local", "docker"],
        help="Running environment: local (subprocess) or docker (container)",
    )
    parser.add_argument(
        "--agent", type=str, default="claude-code",
        choices=["claude-code", "codex", "gemini-cli", "hermes",
                 "opencode", "custom"],
        help="Agent CLI to use (default: claude-code). Use 'custom' with "
             "--agent-cmd for your own agent binary.",
    )
    parser.add_argument(
        "--agent-cmd", type=str, default=None, metavar="BINARY",
        help="(Required with --agent custom) Path or name of the custom "
             "agent CLI binary (e.g., 'my-agent').",
    )
    parser.add_argument(
        "--agent-args", type=str, default="", metavar="ARGS",
        help="(Optional with --agent custom) Extra CLI arguments passed "
             "before the prompt (space-separated).",
    )
    parser.add_argument(
        "--agent-protocol", type=str, default="openai",
        choices=["openai", "anthropic", "gemini"],
        help="(Optional with --agent custom) API protocol the custom agent "
             "speaks. Determines bridge env vars. Default: openai.",
    )

    # ── Model ───────────────────────────────────────────────────────────
    parser.add_argument(
        "--model", type=str, default=DEFAULT_MODEL,
        help=f"Backend model name (default: {DEFAULT_MODEL})",
    )
    parser.add_argument(
        "--api-url", type=str, default=DEFAULT_API_URL,
        help="OpenAI-compatible API URL",
    )
    parser.add_argument(
        "--api-key", type=str, default=DEFAULT_API_KEY,
        help="API key for the backend model",
    )

    # ── Task selection ──────────────────────────────────────────────────
    parser.add_argument("--all", action="store_true", help="Run all 96 tasks")
    parser.add_argument("--limit", type=int, default=None, help="Run first N tasks")
    parser.add_argument(
        "--tasks", type=str, default=None,
        help="Comma-separated task IDs (e.g., '256,214,329')",
    )
    parser.add_argument(
        "--difficulty", type=str, default=None,
        choices=["简单", "中等", "困难", "easy", "medium", "hard"],
        help="Filter by difficulty",
    )
    parser.add_argument(
        "--target-level", type=str, default="hard",
        choices=["easy", "medium", "hard"],
        help="Target character-count difficulty: easy=Q50 (human median), "
             "medium=Q25 (upper quartile), hard=Best (human optimal). "
             "Default: hard.",
    )
    parser.add_argument(
        "--budget", type=int, default=0, metavar="TOKENS",
        help="Token budget per task (0 = unlimited). When set: (1) a strict "
             "budget reminder is injected into the agent prompt, (2) when budget "
             "is exhausted, the agent gets ONE grace turn with a synthetic "
             "\"save now\" message before API access is cut off, (3) if Final.py "
             "is missing, the shortest valid .py file in workdir/ is salvaged. "
             "Token consumption and estimated cost are reported in the summary.",
    )

    # ── Runtime ─────────────────────────────────────────────────────────
    parser.add_argument(
        "--timeout", type=float, default=TASK_TIMEOUT,
        help=f"Per-task timeout in seconds (default: {TASK_TIMEOUT})",
    )
    parser.add_argument(
        "--parallel", type=int, default=1, metavar="N",
        help="Number of tasks to run concurrently (default: 1 = sequential)",
    )
    parser.add_argument(
        "--max-tokens", type=int, default=32000,
        help="Max output tokens per model call (default: 32000)",
    )
    parser.add_argument(
        "--image", type=str, default=DEFAULT_IMAGE,
        help=f"Docker image (default: {DEFAULT_IMAGE})",
    )
    parser.add_argument(
        "--output-dir", type=str, default=None,
        help="Output directory (default: evalscope_outputs/<mode>)",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Preview what would be run without executing",
    )

    args = parser.parse_args()

    # ── Validate custom agent requirements ────────────────────────────
    if args.agent == "custom" and not args.agent_cmd:
        parser.error("--agent-cmd BINARY is required when using --agent custom")

    # ── Windows: register custom agent binary for .cmd resolution ─────
    if args.agent == "custom":
        _register_win_cmd(args.agent_cmd)

    # ── Resolve output directory (created only when we actually run) ────
    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = SCRIPT_DIR / f"evalscope_outputs_{args.mode}"

    # ── Load & filter dataset ───────────────────────────────────────────
    records = load_dataset()
    task_ids = None
    if args.tasks:
        task_ids = [int(x.strip()) for x in args.tasks.split(",")]

    diff_map = {"easy": "简单", "medium": "中等", "hard": "困难"}
    difficulty = diff_map.get(args.difficulty, args.difficulty)

    records = filter_dataset(
        records,
        task_ids=task_ids,
        limit=args.limit if not args.all else None,
        difficulty=difficulty,
    )

    if not records:
        print("No tasks to run (check filters).")
        return

    # ── Lazy import EvalScope ───────────────────────────────────────────
    _check_evalscope()

    # ── Windows workaround: patch subprocess to use .cmd extensions ─────
    _patch_windows_subprocess()

    # ── Docker mode: suppress verbose container output ──────────────────
    if args.mode == "docker":
        # ``ms_enclave`` logger has its own StreamHandler + propagate=False.
        # We defer silencing to just before the run loop, after all lazy
        # imports have fired and the logger is fully set up.
        _suppress_ms_enclave = True
    else:
        _suppress_ms_enclave = False

    # ── Mode-specific prerequisite checks ───────────────────────────────
    if args.mode == "local":
        check_local_prerequisites(records)
    elif args.mode == "docker":
        check_docker_prerequisites(args.image)

    # ── Print header ────────────────────────────────────────────────────
    print_header(
        mode=args.mode,
        framework=args.agent,
        model_name=args.model,
        api_url=args.api_url,
        image=args.image,
        n_tasks=len(records),
        timeout=args.timeout,
        target_level=args.target_level,
        budget_tokens=args.budget,
    )

    # ── Suppress bridge streaming noise ─────────────────────────────────
    # When codex or other agents close their HTTP connection before the
    # bridge finishes writing a streaming response, aiohttp raises
    # ClientConnectionResetError.  This is benign (the agent already got
    # what it needed) but logs a full ERROR stacktrace.  We patch the
    # bridge to treat this as a DEBUG-level event instead.
    _inject_thinking_config(agent=args.agent)
    _suppress_bridge_reset()

    # ── Dry run ─────────────────────────────────────────────────────────
    if args.dry_run:
        if args.mode == "local":
            manifest = load_manifest()
            print("\n[Dry run] Tasks that would be executed:")
            for r in records:
                ws = manifest.get(r["task_id"], {})
                print(
                    f"  task{r['seq_num']:03d}_{r['task_id']}  "
                    f"diff={r['difficulty']}  "
                    f"workspace={ws.get('workspace_path', 'N/A')}"
                )
        else:
            print("\n[Dry run] Task mounts:")
            for r in records[:10]:
                label = f"task{r['seq_num']:03d}_{r['task_id']}"
                vols = build_docker_volumes(r)
                print(f"\n  {label} ({r['difficulty']}):")
                for host, spec in vols.items():
                    print(f"    {host} → {spec['bind']} ({spec['mode']})")
            if len(records) > 10:
                print(f"  ... and {len(records) - 10} more tasks")
        return

    # ── Silence ms_enclave sandbox output (Docker mode) ────────────────
    if _suppress_ms_enclave:
        import logging
        _ms = logging.getLogger("ms_enclave")
        # Only suppress per-line sandbox output (marked with [📦]).
        # Real errors (e.g. "Failed to start Docker sandbox") still pass.
        _orig_info = _ms.info
        _orig_error = _ms.error
        def _filtered_info(msg, *a, **kw):
            if '[📦' not in str(msg): _orig_info(msg, *a, **kw)
        def _filtered_error(msg, *a, **kw):
            if '[📦' not in str(msg): _orig_error(msg, *a, **kw)
        _ms.info = _filtered_info
        _ms.error = _filtered_error

    # ── Run tasks ───────────────────────────────────────────────────────
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"\nRunning {len(records)} task(s) "
          f"(parallel={args.parallel if args.parallel > 1 else 'sequential'})...\n")

    manifest = load_manifest() if args.mode == "local" else {}
    results: List[Dict] = []
    overall_start = time.time()
    print_lock = threading.Lock()
    n_total = len(records)

    def _run_one(idx: int, record: Dict) -> Dict:
        """Wrapper that adds index tracking for ordered progress display."""
        seq_num = record["seq_num"]
        task_id = record["task_id"]
        diff = record.get("difficulty", "")
        label = f"task{seq_num:03d}_{task_id}"

        with print_lock:
            print(f"[{idx:3d}/{n_total}] {label}  diff={diff}  starting...")

        result = run_one_task(
            record,
            mode=args.mode,
            framework=args.agent,
            model_name=args.model,
            api_url=args.api_url,
            api_key=args.api_key,
            max_tokens=args.max_tokens,
            timeout=args.timeout,
            image=args.image,
            manifest=manifest,
            output_dir=output_dir,
            target_level=args.target_level,
            budget_tokens=args.budget,
            custom_agent_cmd=args.agent_cmd or "",
            custom_agent_args=args.agent_args or "",
            custom_agent_protocol=args.agent_protocol,
        )

        elapsed = result.get("elapsed_seconds", 0)
        passed = result.get("passed", False)
        code_bytes = result.get("code_bytes", 0)
        error = result.get("error", "")
        status = result.get("status", "unknown")
        total_tokens = result.get("total_tokens", 0)
        cost_usd = result.get("cost_usd", 0.0)

        if status == "ok" and passed:
            _salvaged = result.get("note", "") or ""
            if "salvaged" in _salvaged.lower():
                icon = f"PASS ({code_bytes}B) ♻salvaged"
            else:
                icon = f"PASS ({code_bytes}B)"
        elif status == "ok":
            icon = f"FAIL ({error[:60] if error else 'verify failed'})"
        else:
            icon = f"ERR  ({error[:60] if error else 'exception'})"

        _exceeded = result.get("budget_exceeded", False)
        _token_info = f"  tokens={total_tokens:,}  cost=${cost_usd:.4f}"
        if _exceeded:
            _token_info += " ⚠BUDGET"
        with print_lock:
            print(f"        {icon}  elapsed={elapsed / 60:.1f}m{_token_info}")

        # ── Save per-task Agent trace & messages ──────────────────────
        _save_task_artifacts(result, label, output_dir)

        # Strip heavy data before collecting into summary JSON
        result.pop("_trace", None)
        result.pop("_messages", None)

        return result

    if args.parallel > 1:
        with ThreadPoolExecutor(max_workers=args.parallel) as executor:
            futures = {
                executor.submit(_run_one, i, record): i
                for i, record in enumerate(records, 1)
            }
            for future in as_completed(futures):
                results.append(future.result())
    else:
        for i, record in enumerate(records, 1):
            results.append(_run_one(i, record))

    total_elapsed = time.time() - overall_start

    # ── Print summary ───────────────────────────────────────────────────
    print_summary(results, total_elapsed, budget_tokens=args.budget)
    save_summary(results, args, total_elapsed, output_dir)

    # ── CoT availability notice ───────────────────────────────────────
    _anthropic_agents = {"claude-code", "gemini-cli"}
    if args.agent in _anthropic_agents:
        # Check cot.txt files for reasoning blocks
        _any_reasoning = False
        for r in results:
            label = f"task{r['seq_num']:03d}_{r['task_id']}"
            cot_path = output_dir / label / "cot.txt"
            if cot_path.exists():
                try:
                    if "REASONING" in cot_path.read_text(encoding="utf-8"):
                        _any_reasoning = True
                        break
                except Exception:
                    pass

        print(f"\n{'─' * 60}")
        if _any_reasoning:
            print(f"  ✅ CoT: DeepSeek thinking mode active with '{args.agent}'")
            print(f"  Reasoning preserved in cot.txt and messages.json")
        else:
            print(f"  ⚠️  CoT: thinking mode may not be active with '{args.agent}'")
            print(f"  For guaranteed CoT, use --agent codex or opencode")
        print(f"{'─' * 60}")


if __name__ == "__main__":
    main()
