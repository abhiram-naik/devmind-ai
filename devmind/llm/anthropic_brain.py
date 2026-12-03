"""Live mode: Claude decides every step through tool use (Messages API, manual agent loop).

We host the loop ourselves (instead of a hosted agent service) because the tools must run
against our own sandboxed workspace and every step is streamed to the UI.
"""

from __future__ import annotations

from typing import Any

import anthropic

from ..tools import TOOL_DEFINITIONS
from .base import BrainError, ToolCall, Turn


class AnthropicBrain:
    name = "claude"

    def __init__(self, model: str, effort: str = "high", client: Any | None = None):
        self.model = model
        self.effort = effort
        # The zero-argument client reads ANTHROPIC_API_KEY from the environment.
        self.client = client or anthropic.Anthropic(max_retries=3, timeout=180.0)

    def next_turn(self, system: str, messages: list[dict[str, Any]]) -> Turn:
        try:
            response = self.client.beta.messages.create(
                model=self.model,
                max_tokens=16000,
                system=system,
                tools=TOOL_DEFINITIONS,
                messages=messages,
                thinking={"type": "adaptive", "display": "summarized"},
                output_config={"effort": self.effort},
                # If the model declines a request, the API retries it on a fallback model.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.AuthenticationError as exc:
            raise BrainError("Anthropic API key is missing or invalid") from exc
        except anthropic.RateLimitError as exc:
            raise BrainError("Anthropic API rate limit reached; try again in a minute") from exc
        except anthropic.APIStatusError as exc:
            raise BrainError(f"Anthropic API error {exc.status_code}") from exc
        except anthropic.APIConnectionError as exc:
            raise BrainError("could not reach the Anthropic API") from exc

        if response.stop_reason == "refusal":
            raise BrainError("the model declined this request")

        text_parts, thinking_parts, calls = [], [], []
        for block in response.content:
            btype = getattr(block, "type", None)
            if btype == "text":
                text_parts.append(block.text)
            elif btype == "thinking" and getattr(block, "thinking", ""):
                thinking_parts.append(block.thinking)
            elif btype == "tool_use":
                calls.append(ToolCall(id=block.id, name=block.name, input=dict(block.input or {})))

        usage = getattr(response, "usage", None)
        return Turn(
            raw_content=response.content,
            text="\n".join(t for t in text_parts if t).strip(),
            thinking="\n".join(thinking_parts).strip(),
            tool_calls=calls,
            stop_reason=response.stop_reason or "end_turn",
            input_tokens=getattr(usage, "input_tokens", 0) or 0,
            output_tokens=getattr(usage, "output_tokens", 0) or 0,
        )
