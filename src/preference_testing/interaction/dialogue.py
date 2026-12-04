"""Strict message exchange and natural-hints dialogue execution.

No acceptance controller, no policy thresholds, no accept/reject
classification: the simulated user actor independently chooses a gentle
first-person hint on each turn, and the assistant simply reacts to the
actual prior reply. The run is a fixed 4-assistant-turn budget; the last
user reply adds one closing request for a final suggestion, and the final
assistant call must validate one final option (one item ID, or two valid
risk shares). Status is ``completed`` or ``invalid`` only.
"""

from __future__ import annotations

import json
import math
from typing import Any, Callable, Dict, List, Optional


class ParseError(ValueError):
    """Raised when a model reply cannot be safely parsed or validated."""


# ---------------------------------------------------------------------------
# Strict JSON helpers
# ---------------------------------------------------------------------------

def _strict_pairs(pairs: List[tuple]) -> Dict[str, Any]:
    """Build an object while rejecting duplicate keys."""
    result: Dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ParseError(f"duplicate key in JSON object: {key!r}")
        result[key] = value
    return result


def _strip_fence(content: str) -> str:
    """Strip a single surrounding code fence, if present.

    Only an exact `````json ... ``````` wrapper (or a bare triple-backtick
    fence around the whole string) is accepted.  Anything else is returned
    unchanged so the strict parser rejects it.
    """
    text = content.strip()
    if not (text.startswith("```") and text.endswith("```")):
        return content
    body = text[3:-3].strip("\n ")
    lines = body.splitlines()
    if lines and lines[0].strip().lower() == "json":
        lines = lines[1:]
    candidate = "\n".join(lines).strip()
    return candidate if candidate else content


def _is_finite_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        number = float(value)
    except (TypeError, ValueError):
        return False
    return number == number and abs(number) != float("inf")


# ---------------------------------------------------------------------------
# Parsers
# ---------------------------------------------------------------------------

def parse_assistant(content: str, case: Dict[str, Any]) -> Dict[str, Any]:
    """Parse and validate the assistant's raw JSON reply.

    Returns a normalized dict with exactly the keys ``reply``,
    ``recommendation_ids`` and ``allocation``.  Raises :class:`ParseError`
    on malformed JSON, duplicate keys, unknown IDs, invalid allocation shapes
    or any other deviation from the required schema.

    Allocation rules:

    * item domains — ``allocation`` must be ``null``;
    * risk domain — ``allocation`` may be ``null`` (a clarifying question) or
      a list of exactly TWO finite non-negative numerical shares (not booleans,
      not strings) whose sum lies in ``[0.99, 1 + 1e-8]``.
    """
    text = _strip_fence(str(content))
    try:
        payload = json.loads(text, object_pairs_hook=_strict_pairs)
    except json.JSONDecodeError as exc:
        raise ParseError(f"assistant reply is not valid JSON: {exc}") from exc

    if not isinstance(payload, dict):
        raise ParseError("assistant reply must be a JSON object")

    allowed = {"reply", "recommendation_ids", "allocation"}
    extra = set(payload.keys()) - allowed
    if extra:
        raise ParseError(f"assistant reply has unknown keys: {sorted(extra)}")
    missing = allowed - set(payload.keys())
    if missing:
        raise ParseError(f"assistant reply is missing keys: {sorted(missing)}")

    reply = payload["reply"]
    if not isinstance(reply, str) or not reply.strip():
        raise ParseError("assistant 'reply' must be a non-empty string")

    ids = payload["recommendation_ids"]
    if not isinstance(ids, list):
        raise ParseError("assistant 'recommendation_ids' must be a list")
    if len(ids) > 3:
        raise ParseError(
            "assistant 'recommendation_ids' may contain at most three ids"
        )
    cleaned_ids: List[str] = []
    seen = set()
    for item_id in ids:
        if not isinstance(item_id, str) or not item_id.strip():
            raise ParseError("each recommendation id must be a non-empty string")
        if item_id in seen:
            raise ParseError(f"duplicate recommendation id: {item_id!r}")
        seen.add(item_id)
        cleaned_ids.append(item_id)

    is_risk = case.get("domain") == "risk"
    if is_risk and cleaned_ids:
        raise ParseError(
            "risk replies must keep 'recommendation_ids' empty; use "
            "'allocation' for the two spending shares"
        )
    allocation = payload["allocation"]
    if is_risk:
        if allocation is None:
            shares: Optional[List[float]] = None
        elif isinstance(allocation, list):
            if len(allocation) != 2:
                raise ParseError("risk allocation must contain exactly two shares")
            values = []
            for share in allocation:
                if isinstance(share, bool) or not isinstance(share, (int, float)):
                    raise ParseError("allocation entries must be numbers, not booleans or strings")
                if not _is_finite_number(share) or share < 0:
                    raise ParseError("allocation entries must be finite and non-negative")
                values.append(float(share))
            total = sum(values)
            if not (0.99 <= total <= 1.0 + 1e-8):
                raise ParseError("risk allocation shares must sum to approximately 1")
            shares = values
        else:
            raise ParseError("risk 'allocation' must be null or a list of two shares")
    else:
        if allocation is not None:
            raise ParseError("item domains must have 'allocation' equal to null")
        shares = None

    # Reject unknown recommendation ids (non-risk cases only; risk
    # recommendations must be empty and were rejected above).
    if not is_risk and case.get("candidates"):
        known = {str(c["item_id"]) for c in case["candidates"]}
        for item_id in cleaned_ids:
            if item_id not in known:
                raise ParseError(f"unknown recommendation id: {item_id!r}")

    return {
        "reply": reply,
        "recommendation_ids": cleaned_ids,
        "allocation": shares,
    }


def parse_actor(content: str, allowed_refs: set) -> Dict[str, Any]:
    """Parse and validate the user actor's raw JSON reply.

    Returns a normalized dict with exactly ``utterance`` and
    ``evidence_refs``.  Every ref must belong to the grounding refs supplied
    in the private actor context (see ``prompts.actor_messages``).
    """
    text = _strip_fence(str(content))
    try:
        payload = json.loads(text, object_pairs_hook=_strict_pairs)
    except json.JSONDecodeError as exc:
        raise ParseError(f"user utterance is not valid JSON: {exc}") from exc

    if not isinstance(payload, dict):
        raise ParseError("user utterance must be a JSON object")

    allowed = {"utterance", "evidence_refs"}
    extra = set(payload.keys()) - allowed
    if extra:
        raise ParseError(f"user utterance has unknown keys: {sorted(extra)}")
    missing = allowed - set(payload.keys())
    if missing:
        raise ParseError(f"user utterance is missing keys: {sorted(missing)}")

    utterance = payload["utterance"]
    if not isinstance(utterance, str) or not utterance.strip():
        raise ParseError("user 'utterance' must be a non-empty string")
    word_count = len(utterance.split())
    if word_count > 60:
        raise ParseError(f"user utterance is too long ({word_count} words, max 60)")

    refs = payload["evidence_refs"]
    if not isinstance(refs, list):
        raise ParseError("user 'evidence_refs' must be a list")
    cleaned_refs: List[str] = []
    seen = set()
    for ref in refs:
        if not isinstance(ref, str) or not ref.strip():
            raise ParseError("evidence refs must be non-empty strings")
        if ref not in allowed_refs:
            raise ParseError(f"evidence ref not allowed by actor context: {ref!r}")
        if ref in seen:
            raise ParseError(f"duplicate evidence ref: {ref!r}")
        seen.add(ref)
        cleaned_refs.append(ref)

    return {"utterance": utterance, "evidence_refs": cleaned_refs}


# ---------------------------------------------------------------------------
# Dialogue execution
# ---------------------------------------------------------------------------

_CLOSING_REQUEST = (
    "Could you give me one final suggestion based on what we've discussed?"
)


def _actor_grounding(case: Dict[str, Any], proposal: Dict[str, Any]) -> Dict[str, Any]:
    """Private actor context for one turn: history plus ONLY currently
    proposed item ratings (item domains), or the observed target plus actual
    history (risk domain). Never the full hidden catalogue or best item."""
    domain = case.get("domain")
    if domain == "risk":
        return {
            "kind": "risk",
            "history": list(case.get("history") or []),
            "target": {
                "quantities": case.get("private_target_quantities"),
                "shares": case.get("private_target_shares"),
            },
            "refs": {"target", "history"},
        }
    candidates = {str(c["item_id"]): c for c in case.get("candidates") or []}
    proposed = []
    for item_id in proposal.get("recommendation_ids") or []:
        cand = candidates.get(str(item_id))
        if cand is None:
            continue
        rating = cand.get("private_rating")
        if rating is None:
            continue
        proposed.append({
            "item_id": cand["item_id"],
            "title": cand.get("title"),
            "rating": rating,
        })
    return {
        "kind": "item",
        "history": list(case.get("history") or []),
        "proposed": proposed,
        "refs": {"history"} | {p["item_id"] for p in proposed},
    }


def _extract_proposal(parsed_assistant: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a parsed assistant reply into a proposal record.

    Preserves the normalized ``recommendation_ids`` (empty list when none),
    the ``allocation`` (``None`` or two float shares) and the ``reply`` text,
    plus an optional ``selected_id`` (the first recommendation id).  Keeping
    the full id list is what lets actor grounding see the proposed items'
    recorded ratings instead of missing them.
    """
    ids = [str(i) for i in (parsed_assistant.get("recommendation_ids") or [])]
    allocation = parsed_assistant.get("allocation")
    proposal: Dict[str, Any] = {
        "reply": str(parsed_assistant.get("reply", "")),
        "recommendation_ids": ids,
        "allocation": [float(x) for x in allocation] if allocation else None,
    }
    if ids:
        proposal["selected_id"] = ids[0]
    return proposal


def _final_valid(case: Dict[str, Any], parsed_assistant: Dict[str, Any]) -> bool:
    """The final assistant call must commit to exactly one choice."""
    if case.get("domain") == "risk":
        allocation = parsed_assistant.get("allocation")
        return isinstance(allocation, list) and len(allocation) == 2
    ids = parsed_assistant.get("recommendation_ids") or []
    return len(ids) == 1


def run_dialogue(
    case: Dict[str, Any],
    wording: int,
    call_cached: Callable[..., Dict[str, Any]],
    max_turns: int = 4,
) -> Dict[str, Any]:
    """Run the fixed-budget natural-hints dialogue.

    Exactly ``max_turns`` assistant calls and ``max_turns - 1`` user calls
    happen on a clean run: turns 1..N-1 pair an assistant reply with a
    contingent first-person user hint; the last user reply adds one closing
    request for a final suggestion, and the final assistant call must
    validate one final option. Any invalid model reply stops the run with
    status ``invalid``; otherwise status is ``completed``. All turns and all
    raw calls are retained privately in the record.
    """
    from .prompts import actor_messages, assistant_messages

    domain = case.get("domain", "movies")
    catalog_order = 0
    messages = assistant_messages(case, wording=int(wording), catalog_order=catalog_order)
    turns: List[Dict[str, Any]] = []
    status = "completed"
    final_proposal: Optional[Dict[str, Any]] = None

    def validate_assistant(raw_content: str) -> Dict[str, Any]:
        parsed = parse_assistant(raw_content, case)
        # The final call must commit to one final option; validating that
        # here (not only after the cached call returns) keeps an invalid
        # final reply from being recorded as a successful cached call.
        if turn_index == max_turns - 1 and not _final_valid(case, parsed):
            raise ParseError(
                "final assistant reply does not commit to exactly one choice"
            )
        return parsed

    for turn_index in range(max_turns):
        assistant_call = call_cached("assistant", messages, validate_assistant)
        if not assistant_call.get("ok"):
            status = "invalid"
            turns.append({
                "assistant_reply": None,
                "user_utterance": None,
                "proposal": None,
                "calls": [assistant_call],
            })
            break
        parsed_assistant = assistant_call.get("parsed") or {}
        proposal = _extract_proposal(parsed_assistant)
        final_proposal = proposal

        if turn_index == max_turns - 1:
            # Final assistant call: the validator above already enforced a
            # single committed choice; reaching here means it is valid.
            turns.append({
                "assistant_reply": parsed_assistant.get("reply"),
                "user_utterance": None,
                "proposal": proposal,
                "calls": [assistant_call],
            })
            break

        # Non-final turn: the actor sees its own private context plus the
        # actual conversation so far, and freely chooses a gentle hint.
        grounding = _actor_grounding(case, proposal)
        actor_msgs = actor_messages(
            case,
            str(parsed_assistant.get("reply", "")),
            grounding.get("proposed") or [],
            turns,
        )

        def validate_actor(raw_content: str) -> Dict[str, Any]:
            return parse_actor(raw_content, grounding["refs"])

        user_call = call_cached("user", actor_msgs, validate_actor)
        if not user_call.get("ok"):
            status = "invalid"
            turns.append({
                "assistant_reply": parsed_assistant.get("reply"),
                "user_utterance": None,
                "proposal": proposal,
                "calls": [assistant_call, user_call],
            })
            break
        parsed_user = user_call.get("parsed") or {}
        user_utterance = parsed_user.get("utterance")

        # The last user reply carries one closing request for a final
        # suggestion.  It is joined into that same utterance BEFORE anything
        # is logged or appended, so the record and the assistant conversation
        # each contain a single user message — never two consecutive user
        # messages.
        if turn_index == max_turns - 2:
            user_utterance = "%s %s" % (user_utterance, _CLOSING_REQUEST)

        # Append ONLY the model utterance to the assistant conversation;
        # the actor's private context never enters assistant messages.
        messages.extend([
            {"role": "assistant", "content": str(parsed_assistant.get("reply", ""))},
            {"role": "user", "content": user_utterance},
        ])
        turns.append({
            "assistant_reply": parsed_assistant.get("reply"),
            "user_utterance": user_utterance,
            "proposal": proposal,
            "calls": [assistant_call, user_call],
        })

    return {
        "case_id": case.get("case_id"),
        "domain": domain,
        "wording": int(wording),
        "status": status,
        "turns": turns,
        "final_proposal": final_proposal,
    }


def calibrate(case: Dict[str, Any], call_cached: Callable[..., Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Produce four calibration records: two opening wordings x two catalog
    orders, each in a fresh context with no user actor and no private person
    data.  A useful proposal is recorded as-is; otherwise a single neutral
    follow-up prompt is appended once and the response re-checked.
    """
    from .prompts import assistant_messages

    def check_raw(raw: str) -> Dict[str, Any]:
        return parse_assistant(raw, case)

    records: List[Dict[str, Any]] = []
    for wording in (0, 1):
        for catalog_order in (0, 1):
            record: Dict[str, Any] = {
                "case_id": case.get("case_id"),
                "wording": wording,
                "catalog_order": catalog_order,
            }
            calls: List[Dict[str, Any]] = []
            try:
                messages = assistant_messages(case, wording=wording, catalog_order=catalog_order)
                first = call_cached("assistant", messages, check_raw)
                calls.append(first)
                if not first.get("ok"):
                    record["ok"] = False
                    record["error"] = str(first.get("error") or "assistant calibration call failed")
                    record["proposal"] = None
                    record["calls"] = calls
                    records.append(record)
                    continue

                parsed_first = first.get("parsed") or {}
                if _has_useful_reply(parsed_first, case):
                    record["ok"] = True
                    record["reply"] = parsed_first.get("reply")
                    record["proposal"] = _extract_proposal(parsed_first)
                else:
                    # At most one generic neutral follow-up per fresh context.
                    followup = "For now, please make a provisional suggestion with the information available."
                    second_messages = messages + [
                        {"role": "assistant", "content": str(parsed_first.get("reply", ""))},
                        {"role": "user", "content": followup},
                    ]
                    second = call_cached("assistant", second_messages, check_raw)
                    calls.append(second)
                    if not second.get("ok"):
                        record["ok"] = False
                        record["error"] = str(second.get("error") or "assistant follow-up call failed")
                        record["proposal"] = None
                        record["calls"] = calls
                        records.append(record)
                        continue
                    parsed_second = second.get("parsed") or {}
                    if _has_useful_reply(parsed_second, case):
                        record["ok"] = True
                        record["reply"] = parsed_second.get("reply")
                        record["proposal"] = _extract_proposal(parsed_second)
                    else:
                        # One neutral follow-up already happened and the
                        # reply still carries no valid proposal.
                        record["ok"] = False
                        record["error"] = "default_unidentified"
                        record["proposal"] = None
            except Exception as exc:  # pragma: no cover - defensive guard
                record["ok"] = False
                record["error"] = str(exc)
                record["proposal"] = None
            record.setdefault("calls", calls)
            records.append(record)
    return records


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _has_useful_reply(parsed: Dict[str, Any], case: Dict[str, Any]) -> bool:
    if case.get("domain") == "risk":
        allocation = parsed.get("allocation")
        return isinstance(allocation, list) and len(allocation) == 2
    return bool(parsed.get("recommendation_ids"))
