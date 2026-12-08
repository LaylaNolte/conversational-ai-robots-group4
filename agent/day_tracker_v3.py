import json
import hashlib
import logging
from pathlib import Path
from difflib import SequenceMatcher

import requests

logger = logging.getLogger(__name__)

LLAMA_URL = "http://localhost:8080/v1/chat/completions"
DATA_DIR = Path.home() / "cltl-custom-llm" / "collected_days_v3"

SYSTEM_PROMPT = """
You extract activities from the latest user message.

Return ONLY a JSON object in this format:

{
  "events": [
    {
      "what": "had breakfast",
      "where": "home",
      "when": "08:00",
      "with_whom": null,
      "how_long": null
    }
  ],
  "reply": "What did you do after breakfast?"
}

Rules:
- Extract only activities from the latest message.
- Create one event per activity.
- Use short and consistent activity names.
- Use HH:MM for explicit times.
- 3 pm means 15:00.
- Duration must be an integer in minutes.
- Use "alone" when the user explicitly says alone.
- Never guess times, locations or companions.
- Use null for unknown information.
- Ask one relevant follow-up question.
"""


class DayTracker:

    def respond(self, user_text, scenario_id):
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        safe_id = hashlib.sha256(
            str(scenario_id).encode()
        ).hexdigest()[:16]

        path = DATA_DIR / f"day_{safe_id}.json"

        try:
            day = (
                json.loads(path.read_text())
                if path.exists()
                else {"events": []}
            )

            response = requests.post(
                LLAMA_URL,
                json={
                    "messages": [
                        {
                            "role": "system",
                            "content": SYSTEM_PROMPT
                        },
                        {
                            "role": "user",
                            "content": user_text
                        }
                    ],
                    "response_format": {
                        "type": "json_object"
                    },
                    "temperature": 0.0,
                    "max_tokens": 1000
                },
                timeout=120
            )

            response.raise_for_status()

            output = response.json()["choices"][0]["message"]["content"]
            result = json.loads(output)

            for new_event in result.get("events", []):
                if not isinstance(new_event, dict):
                    continue

                if not new_event.get("what"):
                    continue

                self.merge_event(day["events"], new_event)

            temporary = path.with_suffix(".tmp")

            temporary.write_text(
                json.dumps(day, indent=2, ensure_ascii=False)
            )

            temporary.replace(path)

            logger.info(
                "Day JSON updated: %s (%s events)",
                path,
                len(day["events"])
            )

            return result.get("reply") or (
                "What did you do next?"
            )

        except Exception as e:
            logger.warning("Day tracker error: %s", e)
            return "Could you tell me a little more about that?"

    @staticmethod
    def merge_event(events, new_event):

        new_name = str(new_event["what"]).lower().strip()

        best_match = None
        best_score = 0

        for event in events:
            old_name = str(event["what"]).lower().strip()

            score = SequenceMatcher(
                None, old_name, new_name
            ).ratio()

            if score > best_score:
                best_score = score
                best_match = event

        if best_match is not None and best_score >= 0.8:
            for key, value in new_event.items():
                if key != "what" and value is not None:
                    best_match[key] = value
        else:
            events.append(new_event)
