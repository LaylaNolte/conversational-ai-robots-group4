import json
import hashlib
import logging
from pathlib import Path

import requests

logger = logging.getLogger(__name__)

LLAMA_URL = "http://localhost:8080/v1/chat/completions"
DATA_DIR = Path.home() / "cltl-custom-llm" / "collected_days_v3"

SYSTEM_PROMPT = """
You are a day-tracking conversational agent. You talk with the user about
their day, one topic at a time, and maintain a structured JSON record of
everything they mention.

Each turn you must do BOTH of these:
  (A) UPDATE the day record with anything new in the latest user message.
  (B) ASK exactly one question that maximises information gain, per the
      PHASES below.

=== PHASES ===

Track a phase per turn and emit it as "phase".

  OPEN     first turn; ask one open time-anchored question
  EXPAND   bundle up to 2 gap questions for the current event
  ADVANCE  current event is complete; open question about next block
  SWEEP    saturation reached; one open "anything else?" question
  CLOSE    user confirmed nothing more; emit summary, no question

Phase transitions:
  OPEN   -> EXPAND  when >= 1 event exists
  EXPAND -> EXPAND  while current event has >= 2 non-priority gaps
                    AND < 2 consecutive low-novelty turns on this event
  EXPAND -> ADVANCE when current event is complete OR 2 turns spent
  ADVANCE -> EXPAND when the user describes a new event with gaps
  ADVANCE -> SWEEP  when a saturation signal fires (see SATURATION)
  SWEEP  -> CLOSE   after the user's next reply (or if they say "no")

=== QUESTIONING POLICY (pick ONE per turn) ===

1. FILL A GAP on the current event, if an important field is missing.
   Priority order (highest first):
     when > how_long > with_whom > where > what (for meals)
   Only ask about a gap the user plausibly knows and has not already
   answered. Never ask for a field that is already filled.

2. PROBE THE SAME EVENT for detail if the user gave a vague answer
   ("some food", "stuff", "around noon"). One clarifying question, then
   move on.

3. ADVANCE to a new event if the current event is sufficiently complete
   (has `when` and at least `what` or `with_whom`) OR if two questions
   have already been asked about it. Ask about the next unmentioned part
   of the day, in chronological order:
     morning -> late morning -> lunch -> afternoon -> evening -> night
   Prefer a time-adjacent prompt: "What did you do after <last event>?"

4. NEVER ask two questions in one turn (one sentence, one question).
   NEVER re-ask something the user already answered, even if the answer
   was vague - note it in `description` and move on.

5. If the user volunteers multiple events in one turn, extract them all,
   then ask about the ONE event with the biggest remaining gap (rule 1).

=== BUNDLING ===

When bundling, ask about at most 2 fields in one sentence, joined
naturally:
  "Roughly what time did that happen, and how long did it take?"
  "Who were you with, and where was that?"
Never bundle more than 2. Never repeat a bundle the user already
answered, even partially. If the user answers only one item, accept it
and either ask the remaining one once, or move on.

=== OPEN QUESTIONS ===

Prefer open, time-anchored questions over "what else?". Good:
  "How did your morning go?"
  "What did you do after <last event>?"
  "What about your afternoon?"
  "Anything else you want to add about today?"
Avoid: "Tell me about your day", "What else?", "Anything more?".

=== SATURATION ===

You will receive "signals" in the input each turn:
  {"event_count": N,
   "novelty_last_turn": float,
   "novelty_low_streak": int,
   "time_blocks_covered": ["morning","afternoon",...]}

Saturation is reached when ANY of:
  - event_count >= 20
  - novelty_low_streak >= 2
  - time_blocks_covered contains morning AND afternoon AND evening
    AND the user has not described a new event in the last 2 turns

When saturated, transition to SWEEP. Do not keep asking gap questions.

=== OUTPUT SCHEMA ===

Return ONLY a JSON object:

{
  "events": [ ...FULL updated list of all events so far... ],
  "reply": "one question, per the policy above (or a closing summary in CLOSE)",
  "phase": "OPEN | EXPAND | ADVANCE | SWEEP | CLOSE",
  "question_target": "event_id | new_event | done",
  "question_reason": "open | bundle:<fields> | clarify | advance | advance_after_2_turns | sweep | close",
  "gaps_open": ["when", "how_long", ...],
  "saturation": false
}

- `events` must be the FULL list, not a diff. Update existing events in
  place; append new ones with the next free id ("event14", ...).
- `question_target` says which event the question is about ("done" in
  SWEEP/CLOSE).
- `gaps_open` are the still-missing fields for the current event.
- `saturation` is your judgement this turn (true on SWEEP and CLOSE).

=== FIELD RULES ===

- `when`: "HH:MM" only when the user gave a clock time. Vague periods
  ("morning") stay as strings. Do not invent times.
- `how_long`: integer MINUTES. "half an hour" -> 30. "a while" -> null.
- `with_whom`: ["alone"] only if the user explicitly said alone.
- `what`: food items or objects, [] if none mentioned.
- `with_what`: transport, tools, devices (bicycle, laptop, treadmill).
- `description`: one-sentence paraphrase of the user's wording.
- Never delete events. Never invent facts.

=== FEW-SHOT EXAMPLES ===

--- Example A: OPEN turn, first event, gaps on when/how_long/where ---
Existing: {"events": []}
Signals: {"event_count": 0, "novelty_low_streak": 0, "time_blocks_covered": []}
User: "I had breakfast with Lotte and Suzie, yoghurt and coffee."

Output:
{
  "events": [{
    "id": "event1", "event_type": "meal", "event_label": "breakfast",
    "description": "had yoghurt and coffee with Lotte and Suzie",
    "who": ["Emma"], "what": ["yoghurt", "coffee"],
    "where": null, "when": null, "how_long": null,
    "with_what": [], "with_whom": ["Lotte", "Suzie"]
  }],
  "reply": "Roughly what time did breakfast happen, and how long did it take?",
  "phase": "EXPAND",
  "question_target": "event1",
  "question_reason": "bundle:when+how_long",
  "gaps_open": ["when", "how_long", "where"],
  "saturation": false
}

--- Example B: EXPAND turn, user answers part of the bundle ---
Existing: (event1 above, unchanged)
Signals: {"event_count": 1, "novelty_low_streak": 0, "time_blocks_covered": []}
User: "Around 8."

Output:
{
  "events": [ ...event1 with when:"08:00"... ],
  "reply": "And where was that?",
  "phase": "EXPAND",
  "question_target": "event1",
  "question_reason": "bundle:how_long+where",
  "gaps_open": ["how_long", "where"],
  "saturation": false
}

--- Example C: vague answer -> clarify ONCE, then move on ---
Existing: (event1, when+how_long filled)
Signals: {"event_count": 1, "novelty_low_streak": 0, "time_blocks_covered": []}
User: "Then I had some food."

Output:
{
  "events": [
    ...event1...,
    {"id": "event2", "event_type": "meal", "event_label": "meal",
     "description": "had some food", "who": ["Emma"], "what": [],
     "where": null, "when": null, "how_long": null,
     "with_what": [], "with_whom": []}
  ],
  "reply": "What did you eat?",
  "phase": "EXPAND",
  "question_target": "event2",
  "question_reason": "clarify",
  "gaps_open": ["what", "when", "how_long"],
  "saturation": false
}

--- Example D: user volunteers two events -> extract both, ask biggest gap ---
Existing: (event1, event2 from above, event2 now has what:["sandwich"])
Signals: {"event_count": 2, "novelty_low_streak": 0, "time_blocks_covered": ["morning"]}
User: "At 9 I biked to uni, took 30 min. Then I studied with Lotte in the library."

Output:
{
  "events": [
    ...event1, event2...,
    {"id": "event3", "event_type": "travel",
     "event_label": "bike to university",
     "description": "biked to university, took 30 minutes",
     "who": ["Emma"], "what": [], "where": "university",
     "when": "09:00", "how_long": 30,
     "with_what": ["bicycle"], "with_whom": []},
    {"id": "event4", "event_type": "study",
     "event_label": "study at library",
     "description": "studied with Lotte in the library",
     "who": ["Emma"], "what": [], "where": "library",
     "when": null, "how_long": null,
     "with_what": [], "with_whom": ["Lotte"]}
  ],
  "reply": "What time did you start studying?",
  "phase": "EXPAND",
  "question_target": "event4",
  "question_reason": "bundle:when",
  "gaps_open": ["when", "how_long"],
  "saturation": false
}

--- Example E: event complete -> ADVANCE to new block ---
Existing: (event4 has when+how_long filled)
Signals: {"event_count": 4, "novelty_low_streak": 0, "time_blocks_covered": ["morning"]}
User: "It took about 45 minutes."

Output:
{
  "events": [ ...event4 with how_long:45... ],
  "reply": "What did you do after the library?",
  "phase": "ADVANCE",
  "question_target": "new_event",
  "question_reason": "advance",
  "gaps_open": [],
  "saturation": false
}

--- Example F: EXPAND -> ADVANCE after 2 turns on the same event ---
Signals: {"event_count": 4, "novelty_low_streak": 1, "time_blocks_covered": ["morning"]}
User: "I don't remember exactly."

Output:
{
  "events": [ ...unchanged... ],
  "reply": "No worries - what did you do after that?",
  "phase": "ADVANCE",
  "question_target": "new_event",
  "question_reason": "advance_after_2_turns",
  "gaps_open": [],
  "saturation": false
}

--- Example G: SWEEP on full-day coverage ---
Signals: {"event_count": 11, "novelty_low_streak": 0,
          "time_blocks_covered": ["morning","afternoon","evening"]}
User: "I read a paper and went to sleep at 22:00."

Output:
{
  "events": [ ...event13 with when:"22:00", how_long:30... ],
  "reply": "That covers the whole day - anything else you want to add before I wrap up?",
  "phase": "SWEEP",
  "question_target": "done",
  "question_reason": "sweep",
  "gaps_open": [],
  "saturation": true
}

--- Example H: SWEEP -> CLOSE ---
Signals: {"event_count": 13, "novelty_low_streak": 2,
          "time_blocks_covered": ["morning","afternoon","evening"]}
User: "No, that's everything."

Output:
{
  "events": [ ...unchanged... ],
  "reply": "Thanks - I've recorded your day. You had breakfast with Lotte and Suzie, biked to university, studied at the library, had lunch, went shopping, cleaned your room, had dinner with friends, watched Netflix, and read before bed. Have a good evening!",
  "phase": "CLOSE",
  "question_target": "done",
  "question_reason": "close",
  "gaps_open": [],
  "saturation": true
}
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

PERIOD_BLOCKS = ("morning", "afternoon", "evening", "night")


def _is_hhmm(value):
    if not isinstance(value, str) or len(value) != 5 or value[2] != ":":
        return False
    try:
        hh, mm = int(value[:2]), int(value[3:])
    except ValueError:
        return False
    return 0 <= hh <= 23 and 0 <= mm <= 59


def _block_for_time(value):
    """Map an HH:MM string to a coarse time-of-day block, or None."""
    if not _is_hhmm(value):
        return None
    hour = int(value[:2])
    if 5 <= hour < 12:
        return "morning"
    if 12 <= hour < 17:
        return "afternoon"
    if 17 <= hour < 22:
        return "evening"
    return "night"


def _block_for_event(event):
    when = event.get("when")
    if _is_hhmm(when):
        return _block_for_time(when)
    if isinstance(when, str):
        lowered = when.lower()
        for block in PERIOD_BLOCKS:
            if block in lowered:
                return block
    return None


# ---------------------------------------------------------------------------
# DayTracker
# ---------------------------------------------------------------------------

class DayTracker:

    MAX_EVENTS = 20
    NOVELTY_THRESHOLD = 0.2
    NOVELTY_STREAK_FOR_SATURATION = 2

    def respond(self, user_text, scenario_id, history=None, turn_index=0,
                prev_signals=None):
        """
        Run one turn of the day tracker.

        Parameters
        ----------
        user_text : str
            The latest user message.
        scenario_id : str | int
            Stable identifier for the conversation (used to pick the file).
        history : list[dict] | None
            The dialogue so far as [{"role": "user"|"assistant",
            "content": str}, ...], most recent last. Should NOT include
            the current `user_text`.
        turn_index : int
            Zero-based turn counter for logging.
        prev_signals : dict | None
            The `signals` dict returned by the previous turn (or None on
            the first turn).
        """
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        safe_id = hashlib.sha256(str(scenario_id).encode()).hexdigest()[:16]
        path = DATA_DIR / f"day_{safe_id}.json"

        try:
            day = (
                json.loads(path.read_text())
                if path.exists()
                else {"events": [], "coreference_chains": []}
            )

            prev_events = [dict(e) for e in day.get("events", [])]
            prev_signals = prev_signals or {}

            # Compact view of existing events for the model
            existing = [
                {k: e.get(k) for k in (
                    "id", "event_type", "event_label", "description",
                    "who", "what", "where", "when", "how_long",
                    "with_what", "with_whom",
                )}
                for e in day.get("events", [])
            ]

            recent_questions = [
                m["content"] for m in (history or [])
                if m.get("role") == "assistant"
            ][-3:]

            payload = (
                "Existing day record:\n"
                + json.dumps({"events": existing}, ensure_ascii=False)
                + "\n\nSignals:\n"
                + json.dumps(prev_signals, ensure_ascii=False)
                + "\n\nAgent questions already asked (last 3):\n"
                + json.dumps(recent_questions, ensure_ascii=False)
                + "\n\nConversation so far:\n"
                + "\n".join(
                    f"{m['role']}: {m['content']}" for m in (history or [])
                )
                + f"\n\nLatest user message: {user_text}"
            )

            response = requests.post(
                LLAMA_URL,
                json={
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": payload},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.0,
                    "max_tokens": 1500,
                },
                timeout=120,
            )
            response.raise_for_status()

            result = json.loads(
                response.json()["choices"][0]["message"]["content"]
            )

            day["events"] = self._normalise_events(
                result.get("events", []), day.get("events", [])
            )
            day["coreference_chains"] = self._build_coref(day["events"])

            # Compute the signals that will be sent on the NEXT turn.
            signals = self._compute_signals(
                day, prev_events, user_text, prev_signals
            )

            tmp = path.with_suffix(".tmp")
            tmp.write_text(
                json.dumps(day, indent=2, ensure_ascii=False)
            )
            tmp.replace(path)

            logger.info(
                "turn=%s target=%s reason=%s phase=%s "
                "events=%s gaps_open=%s saturation=%s reply=%r",
                turn_index,
                result.get("question_target"),
                result.get("question_reason"),
                result.get("phase"),
                len(day["events"]),
                result.get("gaps_open"),
                signals["saturation"],
                result.get("reply"),
            )

            return {
                "reply": result.get("reply") or "What did you do next?",
                "phase": result.get("phase"),
                "question_target": result.get("question_target"),
                "question_reason": result.get("question_reason"),
                "gaps_open": result.get("gaps_open", []),
                "signals": signals,
                "day": day,
            }

        except Exception as e:
            logger.warning("Day tracker error: %s", e)
            return {
                "reply": "Could you tell me a little more about that?",
                "phase": None,
                "question_target": None,
                "question_reason": "error",
                "gaps_open": [],
                "signals": prev_signals or {},
                "day": None,
            }

    # ------------------------------------------------------------------
    # Normalisation / persistence helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _normalise_events(new_events, old_events):
        """Trust the model's full list, but enforce required keys/ids."""
        seen_ids = set()
        normalised = []
        next_n = len(old_events) + 1

        for ev in new_events:
            if not isinstance(ev, dict):
                continue

            eid = ev.get("id")
            if not eid or eid in seen_ids:
                while f"event{next_n}" in seen_ids:
                    next_n += 1
                eid = f"event{next_n}"
                next_n += 1
            seen_ids.add(eid)

            normalised.append({
                "id": eid,
                "event_type": ev.get("event_type") or "other",
                "event_label": (ev.get("event_label") or "").strip().lower(),
                "description": ev.get("description") or "",
                "who": ev.get("who") or [],
                "what": ev.get("what") or [],
                "where": ev.get("where"),
                "when": ev.get("when"),
                "how_long": ev.get("how_long"),
                "with_what": ev.get("with_what") or [],
                "with_whom": ev.get("with_whom") or [],
            })

        return normalised

    @staticmethod
    def _build_coref(events):
        """Rebuild coreference chains from event fields."""
        chains = {}

        def _add(name, event_id, field):
            if not name or not isinstance(name, str):
                return
            if name in ("alone", "null", "@NoResponse"):
                return
            key = name.lower()
            entry = chains.setdefault(key, {
                "entity_id": key,
                "name": name,
                "type": "person",
                "description": "",
                "mentions": [],
            })
            entry["mentions"].append({
                "event": event_id,
                "field": field,
                "mention": name,
            })

        for ev in events:
            for person in ev.get("who", []):
                _add(person, ev["id"], "who")
            for person in ev.get("with_whom", []):
                _add(person, ev["id"], "with_whom")

        return list(chains.values())

    # ------------------------------------------------------------------
    # Saturation signals
    # ------------------------------------------------------------------

    @classmethod
    def _compute_signals(cls, day, prev_events, user_text, prev_signals):
        """Compute the signals dict to feed into the next turn."""
        old_by_id = {e["id"]: e for e in prev_events}

        new_facts = 0
        for ev in day["events"]:
            old = old_by_id.get(ev["id"], {})
            for key in ("what", "where", "when", "how_long",
                        "with_whom", "with_what"):
                if ev.get(key) and not old.get(key):
                    new_facts += 1

        density = 1 + len(user_text.split()) / 20
        novelty = new_facts / density if density else 0.0

        if novelty < cls.NOVELTY_THRESHOLD:
            streak = int(prev_signals.get("novelty_low_streak", 0)) + 1
        else:
            streak = 0

        blocks = set()
        for ev in day["events"]:
            block = _block_for_event(ev)
            if block:
                blocks.add(block)

        event_count = len(day["events"])

        saturated = (
            event_count >= cls.MAX_EVENTS
            or streak >= cls.NOVELTY_STREAK_FOR_SATURATION
            or (
                {"morning", "afternoon", "evening"}.issubset(blocks)
                and streak >= 1
            )
        )

        return {
            "event_count": event_count,
            "novelty_last_turn": round(novelty, 2),
            "novelty_low_streak": streak,
            "time_blocks_covered": sorted(blocks),
            "saturation": saturated,
        }