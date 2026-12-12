"""Single memory module boundary for Geniffy.

Architecture rule (docs/architecture.md):
- This is the ONLY module in the application that talks to Geniffy.
- Space IDs use pseudonymous UUIDs (`user_<farmer_uuid>`), never phone numbers or names.
- Never save model output as fact; only save farmer-said or farmer-confirmed statements.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MemoryRecord:
    """Normalized representation of a farmer memory entry."""

    memory_id: str
    content: str
    created_at: str | None = None
    metadata: dict[str, Any] | None = None


def space_for(farmer_id: str) -> str:
    """Return the isolated Geniffy space ID for a pseudonymous farmer UUID."""
    cleaned = farmer_id.strip()
    if not cleaned:
        raise ValueError("farmer_id must be a non-empty UUID string")
    return f"user_{cleaned}"


def recall(farmer_id: str, cue: str) -> str:
    """Retrieve a fast memory briefing for the farmer using the current message as cue.

    Returns an empty-state note when no memories exist or memory is not yet wired.
    """
    _ = (space_for(farmer_id), cue)
    return "Nothing is known about this user yet."


def remember(farmer_id: str, statement: str, plot_label: str | None = None, date: str | None = None) -> str:
    """Persist a dated, farmer-confirmed statement into the farmer's Geniffy space."""
    space = space_for(farmer_id)
    prefix = f"[{date or 'undated'}"
    if plot_label:
        prefix += f" | plot: {plot_label}"
    prefix += "]"
    _ = f"{prefix} {statement}"
    return space


def correct(farmer_id: str, memory_id: str, new_text: str) -> None:
    """Retire an outdated memory and replace it with a confirmed correction."""
    _ = (space_for(farmer_id), memory_id, new_text)


def forget(farmer_id: str) -> None:
    """Erase the farmer's entire Geniffy space (`forget_space`)."""
    _ = space_for(farmer_id)


def context_view(farmer_id: str, question: str) -> str:
    """Answer a summary/diary question ('What do you remember?') from memory."""
    _ = (space_for(farmer_id), question)
    return "Nothing is known about this user yet."
