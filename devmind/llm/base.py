"""The interface between the agent loop and whatever decides the next action."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class Turn:
    """One assistant turn: optional reasoning summary, visible text, and tool calls.

    ``raw_content`` is appended to the conversation unchanged, which the Claude API requires for
    thinking blocks to stay valid across turns.
    """

    raw_content: Any
    text: str = ""
    thinking: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    stop_reason: str = "end_turn"
    input_tokens: int = 0
    output_tokens: int = 0


class Brain(Protocol):
    name: str

    def next_turn(self, system: str, messages: list[dict[str, Any]]) -> Turn: ...


class BrainError(Exception):
    """The model could not produce a usable turn (refusal, API error, ...)."""
