"""
Custom Agent Runner for EvalScope External Agent Bridge.

Registers a ``custom`` runner that can launch any user-provided CLI binary
as an external agent.  The runner configures the bridge environment variables
based on the selected protocol so the agent's API calls are intercepted and
routed through the bridge proxy.

Usage (via run.py):
    python run.py --mode docker --agent custom --agent-cmd my-agent \\
        --agent-protocol openai --limit 3

Kwargs (passed via ExternalAgentConfig.kwargs):
    * ``cmd``             -- (required) the CLI binary name (e.g. ``my-agent``).
    * ``extra_args``      -- optional list of extra CLI arguments.
    * ``protocol``        -- API protocol the agent speaks:
        ``openai``   (default) → OPENAI_BASE_URL + OPENAI_API_KEY
        ``anthropic``      → ANTHROPIC_BASE_URL + ANTHROPIC_AUTH_TOKEN
        ``gemini``         → GOOGLE_GEMINI_BASE_URL + GEMINI_API_KEY
    * ``auto_install``    -- when True (default False), no-op (custom agents are
      assumed pre-installed by the user).
"""

from typing import Any, Dict, List, Optional

from evalscope.agent.external.runners.base import (
    AgentRunner, AgentRunResult, BridgeEndpoint, ExternalAgentTask,
    RunnerTimeoutError,
)
from evalscope.api.agent import AgentEnvironment
from evalscope.api.registry import register_runner
from evalscope.utils.logger import get_logger

logger = get_logger()

# ── Protocol → environment variable pairs ──────────────────────────────
_PROTOCOL_ENV: Dict[str, Dict[str, str]] = {
    "openai": {
        "base_url": "OPENAI_BASE_URL",
        "api_key": "OPENAI_API_KEY",
        "base_url_suffix": "/openai/v1",
    },
    "anthropic": {
        "base_url": "ANTHROPIC_BASE_URL",
        "api_key": "ANTHROPIC_AUTH_TOKEN",
        "base_url_suffix": "/anthropic/v1",
    },
    "gemini": {
        "base_url": "GOOGLE_GEMINI_BASE_URL",
        "api_key": "GEMINI_API_KEY",
        "base_url_suffix": "/gemini",
    },
}


@register_runner("custom")
class CustomAgentRunner(AgentRunner):
    """Drive a user-provided CLI binary as an external agent.

    The binary receives the task instruction as its last positional argument.
    Bridge environment variables are injected so the agent's API calls are
    transparently proxied through the EvalScope bridge.
    """

    framework: str = "custom"

    def __init__(
        self,
        *,
        cmd: str = "",
        extra_args: Optional[List[str]] = None,
        protocol: str = "openai",
        auto_install: bool = False,
        **_: Any,
    ) -> None:
        if not cmd:
            raise ValueError(
                "CustomAgentRunner requires --agent-cmd <binary>. "
                "Example: --agent custom --agent-cmd my-agent"
            )
        self._cmd = cmd
        self._extra_args = list(extra_args or [])
        self._protocol = protocol if protocol in _PROTOCOL_ENV else "openai"
        self._auto_install = auto_install

    # ------------------------------------------------------------------
    # setup
    # ------------------------------------------------------------------

    async def setup(self, env: AgentEnvironment) -> None:
        """Verify the custom binary is present.  No auto-install."""
        if await self._binary_present(env):
            return
        raise RuntimeError(
            f"CustomAgentRunner: binary '{self._cmd}' not found in the agent "
            f"environment. Please install it manually or bake it into the "
            f"Docker image, then retry."
        )

    async def _binary_present(self, env: AgentEnvironment) -> bool:
        probe = await env.exec(
            ["bash", "-c", f"command -v {self._cmd} && {self._cmd} --version"]
        )
        if probe.returncode == 0:
            logger.debug(f"custom agent probe ({self._cmd}): {probe.stdout.strip()!r}")
            return True
        # Try without --version (some CLIs don't support it)
        probe2 = await env.exec(
            ["bash", "-c", f"command -v {self._cmd}"]
        )
        return probe2.returncode == 0

    # ------------------------------------------------------------------
    # run
    # ------------------------------------------------------------------

    async def run(
        self,
        task: ExternalAgentTask,
        env: AgentEnvironment,
        bridge: BridgeEndpoint,
    ) -> AgentRunResult:
        proto = _PROTOCOL_ENV[self._protocol]
        env_vars: Dict[str, str] = {
            proto["base_url"]: f'{bridge.base_url}{proto["base_url_suffix"]}',
            proto["api_key"]: bridge.trial_token,
        }
        # Suppress telemetry / auto-update where possible
        env_vars.setdefault("IS_SANDBOX", "1")
        env_vars.setdefault("DO_NOT_TRACK", "1")

        # Build the command as a flat argv list.
        cmd: List[str] = [self._cmd]
        cmd.extend(self._extra_args)
        # Prompt as final positional argument (most CLIs accept this)
        cmd.append(task.instruction)

        sample_id = (task.metadata or {}).get("sample_id")
        env_name = getattr(env, "name", type(env).__name__)
        logger.info(
            f"custom agent ({self._cmd}) launching: sample={sample_id} "
            f"env={env_name} protocol={self._protocol} "
            f"timeout={task.timeout}s instruction_chars={len(task.instruction)}"
        )
        result = await env.exec(cmd, timeout=task.timeout, env=env_vars)
        logger.info(
            f"custom agent ({self._cmd}) exited: sample={sample_id} "
            f"rc={result.returncode} wall={result.duration:.1f}s "
            f"stdout={len(result.stdout or '')}B stderr={len(result.stderr or '')}B "
            f"timed_out={result.timed_out}"
        )
        if result.timed_out:
            raise RunnerTimeoutError(
                f"custom agent ({self._cmd}) timed out after {task.timeout}s "
                f"(returncode={result.returncode})"
            )
        if result.returncode != 0:
            tail_stderr = (result.stderr or "").strip()[-2000:]
            tail_stdout = (result.stdout or "").strip()[-2000:]
            raise RuntimeError(
                f"custom agent ({self._cmd}) exited with code {result.returncode}: "
                f"{tail_stderr or tail_stdout}"
            )
        return AgentRunResult(
            output=result.stdout.strip(),
            metrics={
                "wall_time": result.duration,
                "returncode": result.returncode,
            },
        )
