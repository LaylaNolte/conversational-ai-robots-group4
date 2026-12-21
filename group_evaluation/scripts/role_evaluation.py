import json
import csv
import re
from pathlib import Path
from collections import Counter

BASE = Path("group_evaluation")
RESULTS = BASE / "results"

PERSONAS = ["jan", "marieke", "kofi"]

ROLES = ["who", "with_whom", "what", "with_what"]

SUPPORTED = {"with_whom"}

RELATIONS = {
    "wife", "husband", "son", "daughter", "friend",
    "dog", "bird", "postman", "driver", "family"
}


def load_json(path):
    return json.loads(path.read_text())


def normalize(value):
    value = str(value).lower()
    value = re.sub(r"\([^)]*\)", "", value)
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    return " ".join(value.split())


def to_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return [str(x) for x in value if x is not None]
    return [str(value)]


def classify(gold, prediction):
    g = normalize(gold)
    p = normalize(prediction)

    if not g or not p:
        return "incorrect"

    gt = set(g.split())
    pt = set(p.split())

    # Exact identity: distinctive name or full lexical match.
    if g == p:
        return "exact"

    if len(pt - RELATIONS) > 0 and (pt - RELATIONS).issubset(gt):
        return "exact"

    # Partial relation or generic group match.
    if pt & gt:
        return "partial"

    if p == "family" and (
        {"wife", "husband", "son", "daughter"} & gt
    ):
        return "partial"

    return "incorrect"


def save_csv(filename, rows):
    if not rows:
        return

    with (RESULTS / filename).open(
        "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


with open(RESULTS / "event_matching.csv", encoding="utf-8") as f:
    matching = list(csv.DictReader(f))


details = []
summary = []

for persona in PERSONAS:

    gt_data = load_json(
        BASE / "ground_truth" / f"{persona}.json"
    )

    predictions = load_json(
        BASE / "extracted" / f"{persona}.json"
    )["events"]

    persona_matches = [
        r for r in matching if r["persona"] == persona
    ]

    for role in ROLES:

        counts = Counter()
        applicable = 0

        for row in persona_matches:

            if row["match"] == "no_match":
                continue

            gold_id = int(row["gold_id"])
            ext_id = int(row["extracted_id"])

            gold_values = to_list(
                gt_data[f"event{gold_id}"].get(role)
            )

            pred_event = predictions[ext_id - 1]

            pred_values = (
                to_list(pred_event.get(role))
                if role in SUPPORTED else []
            )

            if role not in SUPPORTED:
                continue

            if not gold_values:
                is_empty = (
                    not pred_values
                    or (
                        len(pred_values) == 1
                        and normalize(pred_values[0]) == "alone"
                    )
                )

                counts["correct_absence"] += int(is_empty)
                counts["false_positive"] += int(not is_empty)

                details.append({
                    "persona": persona,
                    "gold_id": gold_id,
                    "extracted_id": ext_id,
                    "match_quality": row["match"],
                    "role": role,
                    "gold_values": "",
                    "predicted_values": " | ".join(pred_values),
                    "exact": 0,
                    "partial": 0,
                    "missing": 0,
                    "false_positive": int(not is_empty),
                    "correct_absence": int(is_empty)
                })
                continue

            applicable += len(gold_values)

            unmatched_predictions = list(pred_values)
            exact = 0
            partial = 0

            for gold in gold_values:

                best = None

                for i, prediction in enumerate(unmatched_predictions):
                    quality = classify(gold, prediction)

                    if quality == "exact":
                        best = (i, "exact")
                        break

                    if quality == "partial" and best is None:
                        best = (i, "partial")

                if best is None:
                    counts["missing"] += 1
                else:
                    i, quality = best
                    unmatched_predictions.pop(i)

                    if quality == "exact":
                        exact += 1
                        counts["exact"] += 1
                    else:
                        partial += 1
                        counts["partial"] += 1

            fp = len(unmatched_predictions)
            counts["false_positive"] += fp

            details.append({
                "persona": persona,
                "gold_id": gold_id,
                "extracted_id": ext_id,
                "match_quality": row["match"],
                "role": role,
                "gold_values": " | ".join(gold_values),
                "predicted_values": " | ".join(pred_values),
                "exact": exact,
                "partial": partial,
                "missing": len(gold_values) - exact - partial,
                "false_positive": fp,
                "correct_absence": 0
            })

        tp = counts["exact"]
        fp = counts["false_positive"]
        fn = counts["missing"]

        precision = tp / (tp + fp) if tp + fp else 0
        recall = tp / (tp + fn) if tp + fn else 0

        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall else 0
        )

        summary.append({
            "persona": persona,
            "role": role,
            "status": "evaluated" if role in SUPPORTED else "unsupported",
            "applicable": applicable,
            "exact": tp,
            "partial": counts["partial"],
            "missing": fn,
            "false_positive": fp,
            "correct_absence": counts["correct_absence"],
            "precision_exact": round(precision, 4),
            "recall_exact": round(recall, 4),
            "f1_exact": round(f1, 4)
        })


save_csv("role_event_details.csv", details)
save_csv("role_metrics.csv", summary)

print("\n=== ROLE EVALUATION ===")

for r in summary:
    print(
        f'{r["persona"]:10} {r["role"]:12} | '
        f'Status={r["status"]:11} '
        f'Exact={r["exact"]:2} '
        f'Partial={r["partial"]:2} '
        f'Missing={r["missing"]:2} '
        f'FP={r["false_positive"]:2} '
        f'Correct absence={r["correct_absence"]:2}'
    )

print("\nSaved:")
print(RESULTS / "role_metrics.csv")
print(RESULTS / "role_event_details.csv")
