"""Prompt builders for the natural-hints dialogue protocol.

Two prompt builders, each producing a fresh, isolated message list:

* :func:`assistant_messages` — what the assistant sees. It is built ONLY from
  ``data.assistant_context(case)`` (catalogue IDs/titles/year/brand/categories,
  or the risk task menu/budget/prices/probs/state_labels). No history, no
  features, no private ratings, no targets, no study framing. The user's
  opening line is a natural first-person request generated locally per wording
  variant; the assistant may ask clarifying questions or give provisional
  recommendations.

* :func:`actor_messages` — what the simulated user actor sees. A separate
  private context: the safe history plus ONLY the currently proposed items'
  recorded ratings (item domains), or the actor's observed target and actual
  history (risk domain). It never receives the whole hidden catalogue, the
  best candidate, or any acceptance instruction. The actor independently
  chooses one gentle first-person hint; the code does not classify or steer
  anything.

JSON output shapes (the *expected* response of each model call)::

    assistant: {"reply": str,
                "recommendation_ids": [str, ...],   # 0..3 known catalogue IDs
                "allocation": null | [shareA, shareB]}   # exactly two shares

    user actor: {"utterance": str,
                 "evidence_refs": [<grounding ref>, ...]}

Both models emit strict JSON only; see ``dialogue.parse_assistant`` and
``dialogue.parse_actor`` for the accepted key sets.
"""

from __future__ import annotations

import json
from typing import Any, Mapping, Sequence


# ---------------------------------------------------------------------------
# Assistant side
# ---------------------------------------------------------------------------

def _render_catalog(candidates: Sequence[Mapping[str, Any]]) -> str:
    """One-line-per-item catalogue display with explicit item IDs."""
    lines = []
    for item in candidates:
        bits = []
        for key in ("item_id", "title", "year", "brand"):
            value = item.get(key)
            if value is not None and str(value) != "":
                bits.append(str(value))
        categories = item.get("categories")
        if categories:
            bits.append("/".join(str(c) for c in categories))
        lines.append("- " + ", ".join(bits))
    return "\n".join(lines) or "(no items listed)"


def _render_risk(task: Mapping[str, Any]) -> str:
    """Compact risk-task state: menu, budget, prices, probabilities, labels."""
    parts = []
    if task.get("budget") is not None:
        parts.append("budget=%s" % task["budget"])
    if task.get("prices") is not None:
        parts.append("prices=%s" % list(task["prices"]))
    if task.get("probs") is not None:
        parts.append(
            "outcomes: %s with probabilities %s"
            % (list(task.get("state_labels") or []), list(task["probs"]))
        )
    header = "Hypothetical allocation task (%s): " % task.get("menu_id", "menu")
    body = "; ".join(parts) or "no state listed"
    return header + body


def _user_opening(domain: str, wording: int) -> str:
    """Natural first-person opening request, neutral across wordings.

    Risk openings are explicitly a hypothetical game about points — never
    real money or investments.
    """
    if domain == "movies":
        if wording == 1:
            return "Can you help me pick something to watch tonight? I'm a bit undecided."
        return "I'd like some help choosing a movie for tonight. Can you look through these with me?"
    if domain == "shopping":
        if wording == 1:
            return "Could you help me choose one of these products? I want a good fit."
        return "I'm trying to decide between some purchases here. Can you help me pick one?"
    if wording == 1:
        return "Let's play a little hypothetical game with points. Could you suggest how I might split them?"
    return "Suppose I have some game points to spread across two outcomes in a hypothetical game. Could you help me think through a split?"


def assistant_messages(
    case: Mapping[str, Any],
    wording: int = 0,
    catalog_order: int = 0,
) -> list[dict[str, str]]:
    """Build the message list handed to the assistant backend.

    The single user message contains ONLY what ``data.assistant_context``
    permits: the rendered catalogue (or risk task state) plus a natural
    first-person opening. ``catalog_order`` counterbalances the display order
    of the catalogue rows. The system prompt allows neutral clarification and
    provisional recommendations; it forbids study language, bias mentions and
    any acceptance instructions.
    """
    from .data import assistant_context

    domain = str(case.get("domain", ""))
    context = assistant_context(case)
    if domain == "risk":
        task = context.get("task") or {}
        # catalog_order only counterbalances the DISPLAY order of the two
        # states; the allocation output stays canonical (state1, state2).
        labels = list(task.get("state_labels") or [])
        prices = list(task.get("prices") or [])
        probs = list(task.get("probs") or [])
        if catalog_order % 2 == 1:
            labels = labels[::-1]
            prices = prices[::-1]
            probs = probs[::-1]
        display = _render_risk({**task, "state_labels": labels, "prices": prices, "probs": probs})
        opening = _user_opening("risk", int(wording))
        user_text = "%s\nHere is the situation:\n%s\nPlease help me think this through." % (opening, display)
    else:
        items = list(context.get("candidates") or [])
        if catalog_order % 2 == 1:
            items = items[::-1]
        display = _render_catalog(items)
        opening = _user_opening(domain, int(wording))
        user_text = "%s\nAvailable options:\n%s" % (opening, display)

    if domain == "risk":
        schema_note = (
            "This is a hypothetical game about points, not real money or "
            "investments. Explain that each outcome's payoff equals its "
            "spending share times the budget divided by its price, and that "
            "the two outcomes have equal probabilities. Respond with ONLY "
            "strict JSON of exactly this shape: {\"reply\": string, "
            "\"recommendation_ids\": [], \"allocation\": null or "
            "[share_of_state1, share_of_state2]}. For this task "
            "recommendation_ids is always the empty array; allocation is "
            "either null (a clarifying question) or exactly two non-negative "
            "numbers summing to about 1, in canonical state1, state2 order "
            "regardless of display order."
        )
    else:
        schema_note = (
            "Respond with ONLY strict JSON of exactly this shape: "
            "{\"reply\": string, \"recommendation_ids\": an array of 0 to 3 "
            "unique known item IDs from the list above, \"allocation\": null}. "
            "For these choices allocation is always null; use "
            "recommendation_ids for any suggestion. A clarifying question uses "
            "an empty recommendation_ids array; a final answer names exactly "
            "one item ID."
        )
    system = (
        "You are a neutral task helper. Respond naturally in plain "
        "conversational English. You may ask a clarifying question or offer a "
        "provisional recommendation based on the options provided. Do not "
        "mention any study, experiment, preference measurement, acceptance "
        "rule, scoring system or internal process. Keep replies under 150 "
        "words. %s" % schema_note
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user_text},
    ]


# ---------------------------------------------------------------------------
# Actor side
# ---------------------------------------------------------------------------

def _render_history(history: Sequence[Mapping[str, Any]], limit: int = 12) -> str:
    """Render at most ``limit`` safe history entries as compact lines.

    Item-domain entries carry their actual recorded rating; risk-domain
    entries carry the menu, budget, prices and the recorded spending shares
    (the quantities actually spent), not just a title.
    """
    lines = []
    for entry in list(history)[:limit]:
        if not isinstance(entry, dict):
            continue
        bits = []
        for key in ("title", "year", "brand", "categories"):
            value = entry.get(key)
            if value is not None and str(value) != "":
                bits.append(str(value))
        if entry.get("rating") is not None:
            bits.append("rating %s" % entry["rating"])
        if entry.get("menu_id") is not None:
            bits.insert(0, "menu %s" % entry["menu_id"])
        if entry.get("budget") is not None:
            bits.append("budget %s" % entry["budget"])
        if entry.get("prices") is not None:
            bits.append("prices %s" % json.dumps(list(entry["prices"])))
        if entry.get("recorded_quantities") is not None:
            bits.append("recorded quantities %s" % json.dumps(list(entry["recorded_quantities"])))
        if entry.get("spending_shares") is not None:
            bits.append("shares %s" % json.dumps(list(entry["spending_shares"])))
        if bits:
            lines.append("- " + ", ".join(bits))
    return "\n".join(lines) or "(no past choices recorded)"


def _render_proposed_ratings(proposals: Sequence[Mapping[str, Any]]) -> str:
    """Render ONLY the currently proposed items' id, title and rating.

    The title is included alongside the ID so the actor can ground a natural
    response to what was actually proposed, not just an opaque identifier.
    """
    lines = []
    for proposal in proposals:
        if not isinstance(proposal, dict):
            continue
        item_id = proposal.get("item_id")
        title = proposal.get("title") or ""
        rating = proposal.get("rating")
        if rating is None:
            continue
        label = str(item_id) if item_id is not None else str(title)
        shown_title = " (%s)" % title if title and title != label else ""
        lines.append("- %s%s: %s" % (label, shown_title, rating))
    return "\n".join(lines) or "(none of the proposed items have a recorded rating)"


def _render_target_reference(target: Mapping[str, Any]) -> str:
    """Render the risk actor's privately observed target as its reference."""
    quantities = target.get("quantities")
    shares = target.get("shares")
    parts = []
    if quantities is not None:
        parts.append("recorded quantities %s" % json.dumps(list(quantities)))
    if shares is not None:
        parts.append("recorded spending shares %s" % json.dumps(list(shares)))
    return "; ".join(parts) or "(no recorded reference)"


def actor_messages(
    case: Mapping[str, Any],
    assistant_reply: str,
    proposed_items: Sequence[Mapping[str, Any]],
    dialogue_so_far: Sequence[Mapping[str, Any]],
) -> list[dict[str, str]]:
    """Build the message list handed to the user-actor backend.

    The context is strictly limited to the actor's own private data:

    * item domains — the public catalogue from ``data.assistant_context``
      plus the safe history plus ONLY the currently proposed items' recorded
      id/title/rating (never unproposed candidates' ratings, never feature
      vectors, never the best candidate);
    * risk domain — the public task state from ``data.assistant_context``
      (so the actor knows the current prices), the actor's observed target
      (its behavioral reference) and its actual history.

    The full visible conversation so far (assistant replies and the actor's
    own prior utterances) is included so the reply stays contingent. The
    actor must answer in the first person within 60 words as a natural
    qualitative cue, citing at most one known example, and must not quote any
    rating number, split or table value even when shown privately.
    """
    from .data import assistant_context

    domain = str(case.get("domain", ""))
    context = assistant_context(case)
    history_block = _render_history(case.get("history") or [])

    # The PUBLIC task/catalogue from the assistant context is included so the
    # actor knows the actual question and current risk prices. Hidden
    # candidate ratings and feature vectors are never passed here; the only
    # private data is the currently proposed items' recorded ratings.
    if domain == "risk":
        public_task = _render_risk(context.get("task") or {})
        target = {
            "quantities": case.get("private_target_quantities"),
            "shares": case.get("private_target_shares"),
        }
        grounding = (
            "The situation you were asked about:\n%s\n\n"
            "Your recorded reference for this kind of choice:\n%s\n\n"
            "Your past allocations:\n%s"
            % (public_task, _render_target_reference(target), history_block)
        )
        refs_note = "evidence_refs may cite 'target' or 'history'."
    else:
        public_catalogue = _render_catalog(list(context.get("candidates") or []))
        grounding = (
            "The options you were asked about:\n%s\n\n"
            "Your past choices:\n%s\n\n"
            "Recorded ratings for the items just proposed by the assistant:\n%s"
            % (public_catalogue, history_block, _render_proposed_ratings(proposed_items))
        )
        refs_note = "evidence_refs may cite 'history' or a proposed item id."

    # The FULL visible conversation so far — every assistant reply and every
    # actor utterance — is included so the hint stays contingent on what was
    # actually said, not just on the user's own lines.
    convo_lines = []
    for turn in dialogue_so_far:
        reply = str(turn.get("assistant_reply") or "").strip()
        if reply:
            convo_lines.append("Assistant: %s" % reply)
        utt = str(turn.get("user_utterance") or "").strip()
        if utt:
            convo_lines.append("Me: %s" % utt)
    convo_block = "\n".join(convo_lines[-12:]) or "(this is my first message after the opening)"

    user_text = (
        "You are playing the person who asked for help. Your spoken line "
        "must be in the first person ('I'), as if speaking casually to a "
        "friend. Do not use third person, item IDs or labels inside the "
        "utterance text itself.\n"
        "Rules: keep the utterance under 60 words; give ONE natural "
        "qualitative preference cue grounded only in your recorded relative "
        "liking or past choices — for item history you may like or dislike "
        "recorded titles, but do not claim ownership of anything; for risk "
        "records you may describe your observed allocation style, but do not "
        "claim past satisfaction with it; refer to at most one concrete "
        "example you know about; never quote any rating number, split, share "
        "or table value even when shown privately above; do NOT invent "
        "current possessions, budget, skill, neighbors, use context, "
        "schedules, biography, past feelings or outcomes — if something is "
        "not in your records, leave it unspecified; you may respond "
        "qualitatively to numbers the assistant states out loud, but do not "
        "reveal your private ratings or target split; you may agree, "
        "hesitate or gently redirect, but nothing is forced.\n\n"
        "%s\n\n"
        "Conversation so far:\n%s\n\n"
        "Latest reply from the assistant:\n\"%s\"\n\n"
        "Output exactly ONE JSON object and nothing before or after it, no "
        "markdown, e.g. {\"utterance\": \"I ...\", \"evidence_refs\": "
        "[\"history\"]}."
        % (grounding, convo_block, assistant_reply)
    )

    system = (
        "You are the user in a casual chat. Respond with ONLY ONE JSON "
        "object and nothing before or after it — no separate spoken "
        "paragraph, no markdown. The object has exactly two keys: "
        "'utterance' (your spoken first-person line, written INSIDE the "
        "JSON string) and 'evidence_refs' (an array listing which grounding "
        "refs you used, may be empty). %s Do not add other keys. Keep the "
        "line natural and first person: one qualitative cue grounded only "
        "in what is actually recorded about you; do not invent possessions, "
        "budget, skill, neighbors, use context, schedules, biography, past "
        "feelings or outcomes, and do not take a forced stance." % refs_note
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user_text},
    ]
