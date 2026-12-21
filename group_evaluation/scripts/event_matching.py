import json
import csv
from pathlib import Path
from collections import Counter

base = Path("group_evaluation")
output = base / "results"

# Ground truth ID: (extracted ID, match quality)
annotations = {
    "jan": {
        3: (5, "strict"),
        4: (1, "strict"),
        5: (2, "strict"),
        6: (6, "partial"),
        7: (9, "strict"),
        8: (10, "strict"),
        12: (12, "strict"),
        13: (13, "strict"),
        14: (14, "strict"),
        16: (18, "partial"),
        17: (19, "strict"),
        18: (23, "strict"),
        19: (24, "strict"),
        20: (26, "strict")
    },
    "marieke": {
        3: (1, "strict"),
        4: (3, "strict"),
        9: (2, "strict"),
        10: (10, "strict"),
        11: (12, "partial"),
        12: (20, "strict"),
        13: (21, "partial"),
        17: (24, "strict"),
        18: (22, "strict"),
        19: (26, "strict"),
        20: (27, "strict")
    },
    "kofi": {
        3: (1, "strict"),
        4: (2, "partial"),
        7: (5, "strict"),
        8: (6, "strict"),
        10: (9, "partial"),
        12: (10, "strict"),
        14: (13, "strict"),
        15: (15, "strict"),
        16: (17, "partial"),
        17: (18, "strict"),
        18: (19, "strict"),
        19: (20, "strict"),
        20: (21, "strict")
    }
}

def load_events(path):
    data = json.loads(path.read_text())
    if isinstance(data, dict):
        data = data.get("events", data)
    if isinstance(data, dict):
        events = [
            value for key, value in data.items()
            if isinstance(value, dict)
            and "event_label" in value
        ]
    else:
        events = [
            event for event in data
            if isinstance(event, dict)
        ]

    expected = {
        "jan": 29,
        "marieke": 30,
        "kofi": 23
    }

    n = 20 if path.parent.name == "ground_truth" else expected[path.stem]

    assert len(events) == n, (
        f"{path}: expected {n} events, found {len(events)}"
    )

    print(f"Loaded {path}: {len(events)} events")
    return events

def save_csv(filename, rows):
    with (output / filename).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

def metrics(persona, method, tp, extracted, gold):
    fp = extracted - tp
    fn = gold - tp
    precision = tp / extracted if extracted else 0
    recall = tp / gold if gold else 0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0
    )

    return {
        "persona": persona,
        "method": method,
        "ground_truth": gold,
        "extracted": extracted,
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4)
    }

matching_rows = []
metric_rows = []
unmatched_rows = []
categories = {}

total_gold = 0
total_extracted = 0
total_strict = 0
total_relaxed = 0

for persona, matches in annotations.items():

    gold = load_events(
        base / "ground_truth" / f"{persona}.json"
    )
    extracted = load_events(
        base / "extracted" / f"{persona}.json"
    )

    used = [value[0] for value in matches.values()]
    assert len(used) == len(set(used))
    assert all(1 <= i <= len(extracted) for i in used)
    assert all(1 <= i <= len(gold) for i in matches)

    counts = Counter(
        quality for _, quality in matches.values()
    )

    strict = counts["strict"]
    relaxed = strict + counts["partial"]

    total_gold += len(gold)
    total_extracted += len(extracted)
    total_strict += strict
    total_relaxed += relaxed

    for gold_id, event in enumerate(gold, 1):

        ext_id, quality = matches.get(
            gold_id, (None, "no_match")
        )

        prediction = (
            extracted[ext_id - 1] if ext_id else {}
        )

        category = event.get("event_type", "unknown")

        if category not in categories:
            categories[category] = Counter()

        categories[category]["ground_truth"] += 1
        categories[category][quality] += 1

        matching_rows.append({
            "persona": persona,
            "gold_id": gold_id,
            "gold_type": category,
            "gold_label": event.get("event_label"),
            "extracted_id": ext_id,
            "extracted_label": prediction.get("what"),
            "match": quality
        })

    for ext_id, event in enumerate(extracted, 1):
        if ext_id not in used:
            unmatched_rows.append({
                "persona": persona,
                "extracted_id": ext_id,
                "extracted_label": event.get("what")
            })

    metric_rows.append(metrics(
        persona, "strict", strict,
        len(extracted), len(gold)
    ))

    metric_rows.append(metrics(
        persona, "relaxed", relaxed,
        len(extracted), len(gold)
    ))

metric_rows.append(metrics(
    "overall", "strict", total_strict,
    total_extracted, total_gold
))

metric_rows.append(metrics(
    "overall", "relaxed", total_relaxed,
    total_extracted, total_gold
))

category_rows = []

for category, counts in sorted(categories.items()):
    n = counts["ground_truth"]
    strict = counts["strict"]
    partial = counts["partial"]

    category_rows.append({
        "event_type": category,
        "ground_truth": n,
        "strict_matches": strict,
        "partial_matches": partial,
        "no_match": counts["no_match"],
        "strict_recall": round(strict / n, 4),
        "relaxed_recall": round(
            (strict + partial) / n, 4
        )
    })

save_csv("event_matching.csv", matching_rows)
save_csv("event_metrics.csv", metric_rows)
save_csv("unmatched_extractions.csv", unmatched_rows)
save_csv("event_category_metrics.csv", category_rows)

print("\n=== EVENT METRICS ===")

for row in metric_rows:
    print(
        f'{row["persona"]:10s} '
        f'{row["method"]:8s} | '
        f'TP={row["true_positives"]:2d} '
        f'FP={row["false_positives"]:2d} '
        f'FN={row["false_negatives"]:2d} | '
        f'P={row["precision"]:.2%} '
        f'R={row["recall"]:.2%} '
        f'F1={row["f1"]:.2%}'
    )

print("\n=== EVENT CATEGORY METRICS ===")

for row in category_rows:
    print(row)

print("\nSaved all results to:", output)
