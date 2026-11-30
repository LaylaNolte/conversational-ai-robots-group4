
import argparse
import json
import os
from datetime import datetime

from openai import OpenAI

from src.cltl.demo_chatbot.day_interviewer import (
    DayInterviewer,
    LLAMA_CPP_URL,
    EXAMPLE_DAYS,
    OUTPUT_FOLDER,
    get_events_schema,
    parse_json,
    slug,
)


class AdaptiveDayInterviewer(DayInterviewer):

    MAX_EVENTS = 20
    SATURATION_LIMIT = 2

    def __init__(self, client, model,
                 examples_folder=EXAMPLE_DAYS,
                 output_folder=OUTPUT_FOLDER):

        super().__init__(
            client,
            model,
            examples_folder,
            output_folder,
            part_of_day=True,
        )

        self.history = []
        self.no_progress = 0
        self.asked_gaps = set()
        self.asked_periods = set()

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

    def extract_adaptive_events(self):

        instruction = f"""
        Reconstruct the day of {self.name} from the conversation.
        Return all distinct activities explicitly mentioned by the user.

        Use these event types:
        {", ".join(self.event_types)}

        Rules:
        - Extract multiple events when mentioned.
        - Merge details about the same event.
        - Apply corrections made by the user.
        - Do not invent activities or missing details.
        - Do not treat questions as facts.
        - Use null for unknown times and durations.
        - Use empty lists for unknown list fields.
        - Express start_time as HH:MM.
        - Express how_long in minutes.
        - Resolve references using the conversation.
        - Return at most 20 events in chronological order.
        """

        conversation = "\n".join(
            f"{speaker}: {text}"
            for speaker, _, text in self.history
        )

        response = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            messages=[
                {"role": "system", "content": instruction},
                {"role": "user", "content": conversation},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "events",
                    "schema": get_events_schema(self.event_types),
                },
            },
        )

        return parse_json(
            response.choices[0].message.content
        )["events"]

    def information_signature(self, day):

        fields = [
            "event_label",
            "description",
            "what",
            "where",
            "when",
            "how_long",
            "with_whom",
            "with_what",
        ]

        return json.dumps(
            [
                {field: event.get(field) for field in fields}
                for event in day.values()
            ],
            sort_keys=True,
        )

    def _on_adaptive(self, utterance):

        self.history.extend([
            ("Agent", self.question_id, self.question),
            ("User", self.turn_id, utterance),
        ])

        previous = self.information_signature(self.day)

        try:
            extracted = self.extract_adaptive_events()
        except Exception as error:
            print("Extraction error:", error)
            return self.ask(
                "Sorry, could you tell me that again?"
            )

        updated_day = {}

        for index, slots in enumerate(
            extracted[:self.MAX_EVENTS], start=1
        ):
            self.turns = list(self.history)
            event = self.make_event(slots)

            # Do not assign a default morning to unknown times.
            if not slots.get("start_time"):
                event["when"] = []

            updated_day[f"event{index}"] = event

        self.day = updated_day

        current = self.information_signature(self.day)

        if current == previous:
            self.no_progress += 1
        else:
            self.no_progress = 0

        self.save()

        if len(self.day) >= self.MAX_EVENTS:
            return self.finish()

        if self.no_progress >= self.SATURATION_LIMIT:
            return self.finish()

        return self.next_adaptive_question()

    def next_adaptive_question(self):

        events = list(self.day.values())

        if not events:
            return self.ask(
                "What was the first thing you did that day?"
            )

        labels = [
            event["event_label"]
            for event in events[-3:]
            if event["event_label"]
        ]

        summary = (
            "So far, I noted: "
            + ", ".join(labels)
            + ". "
        )

        # Ask about missing periods of the day.
        periods = ["morning", "afternoon", "evening"]

        covered = {
            period
            for event in events
            for period in periods
            if period in event.get("when", [])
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

        # Bundle questions about missing event details.
        gap_questions = {
            "where": "where did it happen",
            "with_whom": "who were you with",
            "when": "what time did it start",
            "how_long": "how long did it take",
            "what": "what did it involve",
            "with_what": "what did you use",
        }

        for event in events:

            label = event["event_label"]
            missing = []

            for role, question in gap_questions.items():

                key = (label.lower(), role)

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
                    question for _, question in selected
                )

                return self.ask(
                    summary
                    + f"About {label}, {questions}?"
                )

        return self.ask(
            "Is there anything else you did that day, "
            "or anything I misunderstood?"
        )

    def save(self, with_chains=False):

        if not self.path and self.day:

            os.makedirs(self.output_folder, exist_ok=True)

            filename = (
                f"day_{slug(self.name)}_adaptive_"
                f"{datetime.now():%Y%m%d_%H%M%S}.json"
            )

            self.path = os.path.join(
                self.output_folder, filename
            )

        super().save(with_chains=with_chains)


def main():

    parser = argparse.ArgumentParser(
        description="Adaptive Day Interviewer"
    )

    parser.add_argument("--url", default=LLAMA_CPP_URL)
    parser.add_argument("--examples", default=EXAMPLE_DAYS)
    parser.add_argument("--output", default=OUTPUT_FOLDER)

    args = parser.parse_args()

    client = OpenAI(
        base_url=args.url,
        api_key="sk-no-key-required",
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
        except (EOFError, KeyboardInterrupt):
            utterance = "stop"

        print("Agent:", agent.respond(utterance))


if __name__ == "__main__":
    main()
