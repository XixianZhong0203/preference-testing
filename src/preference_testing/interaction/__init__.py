"""Natural first-person dialogue protocol (natural hints, no acceptance controller)."""
from .prompts import assistant_messages, actor_messages
from .dialogue import ParseError, parse_assistant, parse_actor, run_dialogue, calibrate


__all__ = [
    "assistant_messages",
    "actor_messages",
    "ParseError",
    "parse_assistant",
    "parse_actor",
    "run_dialogue",
    "calibrate",
]
