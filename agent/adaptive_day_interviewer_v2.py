
import argparse
import json
import os
import time
from datetime import datetime

from openai import OpenAI

from src.cltl.demo_chatbot.day_interviewer import (
    DayInterviewer,
    LLAMA_CPP_URL,
    EXAMPLE_DAYS,
    OUTPUT_FOLDER,
    slug,
)


class AdaptiveDayInterviewer(DayInterviewer):

    MAX_EVENTS = 20
    SATURATION_LIMIT = 2

    def __init__(
        self,
        client,
        model,
        examples_folder=EXAMPLE_DAYS,
        output_folder=OUTPUT_FOLDER,
    ):
        super().__init__(
            client,
            model,
            examples_folder,
            output_folder,
            part_of_day=True,
        )

        self.history = []
        self.entities = set()
        self.no_progress = 0
        self.asked_gaps = set()
        self.asked_periods = set()
        self.response_times = []
        self.explicitly_alone = set()
        self.pending_input = []

    def start(self):
        self.turn_id = 1
        return (
            "Hi! I would love to hear about your day. "
            "What is your name?"
        )

    def _on_home(self, utterance):
        self.home = utterance.strip()
        self.state = "adaptive"

        return self.ask(
            "Can you tell me about your day, "
            "from the moment you woke up?"
        )

    def ask(self, question):
        self.question = question
        self.question_id = self.turn_id + 1
        return question

    def extraction_schema(self):

        properties = {
            "id": {"type": "string"},
            "label": {"type": "string"},
            "type": {
                "type": "string",
                "enum": self.event_types,
            },
            "description": {"type": "string"},
            "where": {"type": "string"},
            "when": {"type": "string"},
            "minutes": {"type": "integer"},
            "people": {
                "type": "array",
                "items": {"type": "string"},
            },
            "what": {
                "type": "array",
                "items": {"type": "string"},
            },
            "objects": {
                "type": "array",
                "items": {"type": "string"},
            },
            "alone": {"type": "boolean"},
        }

        return {
            "type": "object",
            "properties": {
                "events": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": properties,
                        "required": ["id", "label"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["events"],
            "additionalProperties": False,
        }

    def extract_updates(self, exchanges):

        memory = [
            {
                "id": key,
                "label": event["event_label"],
                "description": event["description"],
                "people": event["with_whom"],
                "when": event["when"],
            }
            for key, event in self.day.items()
        ]

        instruction = """
Extract activities from the latest user answer(s).
Return only new events or updates to existing events.

Rules:
- Extract every distinct activity in the answer.
- Keep activities in the order mentioned.
- Use an existing event id when updating it.
- Use id "new" for a new activity.
- Include label and type for new activities.
- Include only fields supported by the user's answer.
- Fill people, location, time and objects when stated.
- Resolve pronouns using the available context.
- Set alone to true only when explicitly stated.
- Never invent details.
- Never infer an exact starting time.
- An end time is not a starting time.
- Use morning, afternoon or evening when stated.
- Use HH:MM for explicit starting times.
- Use minutes for duration.
- Omit unknown fields.
- Questions are context, not facts.
- Return an empty events list if nothing is new.
"""

        context = {
            "narrator": self.name,
            "known_people": sorted(self.entities),
            "existing_events": memory,
            "latest_exchanges": [
                {"speaker": speaker, "text": text}
                for speaker, _, text in exchanges
            ],
        }

        response = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            max_tokens=1200,
            messages=[
                {
                    "role": "system",
                    "content": instruction,
                },
                {
                    "role": "user",
                    "content": json.dumps(context),
                },
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "event_updates",
                    "schema": self.extraction_schema(),
                },
            },
        )

        result = json.loads(
            response.choices[0].message.content
        )

        return result["events"]

    def new_event(self, update):

        return {
            "event_type": update.get("type", "other"),
            "event_label": update["label"],
            "who": [self.name],
            "what": [],
            "description": update["label"],
            "agent_turn": [],
            "human_turn": [],
            "where": [],
            "when": [],
            "how_long": None,
            "with_what": [],
            "with_whom": [],
        }

    def apply_update(self, update, exchanges):

        event_id = update["id"]

        if event_id == "new":

            label = update["label"].strip().lower()

            matching = [
                key
                for key, event in self.day.items()
                if event["event_label"].strip().lower() == label
            ]

            if len(matching) == 1:
                event_id = matching[0]

            else:
                if len(self.day) >= self.MAX_EVENTS:
                    return

                event_id = f"event{len(self.day) + 1}"

                self.day[event_id] = self.new_event(update)

        if event_id not in self.day:
            return

        event = self.day[event_id]

        if update.get("type") in self.event_types:
            event["event_type"] = update["type"]

        if update.get("description"):
            event["description"] = update["description"]

        if update.get("where"):
            event["where"] = [update["where"]]

        if update.get("when"):

            value = update["when"].strip().lower()

            event["when"] = [value]

            if ":" in value:
                try:
                    hour = int(value.split(":")[0])

                    if 5 <= hour < 12:
                        event["when"].append("morning")
                    elif 12 <= hour < 18:
                        event["when"].append("afternoon")
                    elif 18 <= hour < 24:
                        event["when"].append("evening")
                    else:
                        event["when"].append("night")

                except ValueError:
                    pass

        if (
            "minutes" in update
            and update["minutes"] >= 0
        ):
            event["how_long"] = update["minutes"]

        if update.get("people"):

            people = [
                person.strip()
                for person in update["people"]
                if person.strip()
                and person.strip().lower()
                not in {
                    self.name.lower(),
                    "alone",
                    "nobody",
                }
            ]

            event["with_whom"] = list(dict.fromkeys(people))
            self.entities.update(people)

            if people:
                self.explicitly_alone.discard(event_id)

        if update.get("alone"):
            event["with_whom"] = []
            self.explicitly_alone.add(event_id)

        if update.get("what"):
            event["what"] = update["what"]

        if update.get("objects"):
            event["with_what"] = update["objects"]

        for speaker, turn_id, text in exchanges:

            field = (
                "agent_turn"
                if speaker == "Agent"
                else "human_turn"
            )

            turn = {
                "turn_id": turn_id,
                "utterance": text,
            }

            if turn not in event[field]:
                event[field].append(turn)

    def information_signature(self):

        return json.dumps(
            {
                "events": {
                    key: {
                        field: value
                        for field, value in event.items()
                        if field not in {
                            "agent_turn",
                            "human_turn",
                        }
                    }
                    for key, event in self.day.items()
                },
                "alone": sorted(self.explicitly_alone),
            },
            sort_keys=True,
        )

    def _on_adaptive(self, utterance):

        started = time.perf_counter()

        exchange = [
            ("Agent", self.question_id, self.question),
            ("User", self.turn_id, utterance),
        ]

        self.history.extend(exchange)

        exchanges = self.pending_input + exchange

        previous = self.information_signature()

        updates = None

        for attempt in range(2):

            try:
                updates = self.extract_updates(exchanges)
                break

            except Exception as error:
                print(
                    f"Extraction attempt {attempt + 1}:",
                    error,
                )

        if updates is None:

            self.pending_input = exchanges

            return self.ask(
                "I've noted your answer. "
                "Is there anything else you did that day?"
            )

        self.pending_input = []

        for update in updates:
            self.apply_update(update, exchanges)

        current = self.information_signature()

        if current == previous:
            self.no_progress += 1
        else:
            self.no_progress = 0

        self.save()

        elapsed = time.perf_counter() - started

        self.response_times.append(elapsed)

        print(
            f"[Processing: {elapsed:.1f}s | "
            f"Events: {len(self.day)}]"
        )

        if len(self.day) >= self.MAX_EVENTS:
            return self.finish()

        if self.no_progress >= self.SATURATION_LIMIT:
            return self.finish()

        return self.next_adaptive_question()

    def next_adaptive_question(self):

        if not self.day:
            return self.ask(
                "What was the first thing you did that day?"
            )

        labels = [
            event["event_label"]
            for event in list(self.day.values())[-3:]
        ]

        summary = (
            "So far, I noted: "
            + ", ".join(labels)
            + ". "
        )

        periods = ["morning", "afternoon", "evening"]

        covered = {
            period
            for event in self.day.values()
            for period in periods
            if period in event["when"]
        }

        for period in periods:

            if (
                period not in covered
                and period not in self.asked_periods
            ):
                self.asked_periods.add(period)

                return self.ask(
                    summary
                    + f"What else did you do in the {period}?"
                )

        gap_questions = {
            "where": "where did it happen",
            "with_whom": "who were you with",
            "when": "what time did it start",
            "how_long": "how long did it take",
        }

        for event_id, event in self.day.items():

            missing = []

            for role, question in gap_questions.items():

                key = (event_id, role)

                if (
                    role == "with_whom"
                    and event_id in self.explicitly_alone
                ):
                    continue

                if (
                    not event.get(role)
                    and key not in self.asked_gaps
                ):
                    missing.append((key, question))

            if missing:

                selected = missing[:2]

                for key, _ in selected:
                    self.asked_gaps.add(key)

                questions = " and ".join(
                    question
                    for _, question in selected
                )

                return self.ask(
                    f"About {event['event_label']}, "
                    f"{questions}?"
                )

        return self.ask(
            "Is there anything else you did that day, "
            "or anything I misunderstood?"
        )

    def get_coreference_chains(self):

        chains = {}

        for event_id, event in self.day.items():

            for field in ["who", "with_whom"]:

                for person in event.get(field, []):

                    key = person.strip().lower()

                    if key not in chains:

                        chains[key] = {
                            "entity_id": slug(key),
                            "name": person,
                            "type": "person",
                            "description": (
                                "the narrator"
                                if key == self.name.lower()
                                else "person mentioned"
                            ),
                            "mentions": [],
                        }

                    chains[key]["mentions"].append({
                        "event": event_id,
                        "field": field,
                        "mention": person,
                    })

        return list(chains.values())

    def save(self, with_chains=False):

        if not self.day:
            return

        if not self.path:

            os.makedirs(
                self.output_folder,
                exist_ok=True,
            )

            filename = (
                f"day_{slug(self.name)}_adaptive_v2_"
                f"{datetime.now():%Y%m%d_%H%M%S}.json"
            )

            self.path = os.path.join(
                self.output_folder,
                filename,
            )

        output = dict(self.day)

        if with_chains:
            output["coreference_chains"] = (
                self.get_coreference_chains()
            )

        with open(
            self.path,
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                output,
                file,
                indent=2,
                ensure_ascii=False,
            )

    def finish(self):

        self.done = True
        self.state = "done"

        self.save(with_chains=True)

        if self.response_times:

            average = (
                sum(self.response_times)
                / len(self.response_times)
            )

            print(
                f"Average processing time: {average:.1f}s"
            )

        if self.pending_input:
            print(
                "Warning: some answers could not be extracted."
            )

        print(f"Events collected: {len(self.day)}")
        print(f"Saved to: {self.path}")

        return (
            "Thank you for telling me about your day!"
        )


def main():

    parser = argparse.ArgumentParser(
        description="Adaptive Day Interviewer V2"
    )

    parser.add_argument("--url", default=LLAMA_CPP_URL)
    parser.add_argument("--examples", default=EXAMPLE_DAYS)
    parser.add_argument("--output", default=OUTPUT_FOLDER)

    args = parser.parse_args()

    client = OpenAI(
        base_url=args.url,
        api_key="sk-no-key-required",
        timeout=45.0,
        max_retries=0,
    )

    model = client.models.list().data[0].id

    agent = AdaptiveDayInterviewer(
        client,
        model,
        args.examples,
        args.output,
    )

    print("Agent:", agent.start())

    while not agent.done:

        try:
            utterance = input("You: ")
            print("Agent:", agent.respond(utterance))

        except (EOFError, KeyboardInterrupt):
            print("\nAgent:", agent.finish())
            break


if __name__ == "__main__":
    main()
