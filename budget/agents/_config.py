"""
Shared LLM configuration for all agents: OpenCode Go backend + cost logging.

Importing this module points the OpenAI Agents SDK at Go's Responses API
(https://opencode.ai/inference/go/openai/v1) instead of api.openai.com.
Go uses a monthly subscription with usage allowances.

Set OPENAI_BASE_URL / OPENAI_API_KEY in the environment to override.
"""

from __future__ import annotations

import os
from uuid import uuid4

from agents import ModelSettings, RunConfig, set_tracing_disabled

os.environ.setdefault("OPENAI_BASE_URL", "https://opencode.ai/inference/go/openai/v1")
set_tracing_disabled(
    True
)  # traces would go to OpenAI's platform, which we no longer use

MODEL = "gpt-6-luna"

# Go prices for gpt-6-luna, $ per 1M tokens — https://opencode.ai/docs/console/go
# ponytail: cached-token discounts ignored; this estimates allowance usage, not extra billing
PRICE_INPUT = 0.10
PRICE_OUTPUT = 0.50


def new_run_config() -> RunConfig:
    """Return the routing headers Go requires, with one session ID per agent run."""
    return RunConfig(
        model_settings=ModelSettings(
            extra_headers={
                "x-opencode-session": str(uuid4()),
                "User-Agent": "budget-tracker/1.0",
            }
        )
    )


def log_cost(result, label: str) -> None:
    """Print token usage and estimated $ cost for a finished Runner result."""
    u = result.context_wrapper.usage
    cost = (u.input_tokens * PRICE_INPUT + u.output_tokens * PRICE_OUTPUT) / 1_000_000
    print(
        f"[llm-cost] {label}: {u.input_tokens} in / {u.output_tokens} out -> ${cost:.5f}"
    )
