import json
import csv
import re
from pathlib import Path
from datetime import datetime

BASE = Path("group_evaluation")
RESULTS = BASE / "results"
PERSONAS = ["jan", "marieke", "kofi"]

ALIASES = {
    "home": ["his house", "her house", "house"],
    "park": ["park"],
    "work": ["workplace"],
}

def norm(value):
    return " ".join(
        re.sub(r"[^a-z0-9 ]", " ",
               str(value).lower()).split()
    )

def parse_time(value):
    if not value:
        return None
    match = re.search(r'(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)', str(value))
    if not match:
        return None
    return int(match.group(1)) * 60 + int(match.group(2))

def parse_duration(value, unit=None):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        number = float(value)
        if unit and str(unit).lower() in ["hour", "hours", "h"]:
            return number * 60
        return number
    except (ValueError, TypeError):
        return None

def location_quality(prediction, gold):
    if not prediction or not gold:
        return "not_evaluable", None

    p = norm(prediction)
    normalized_gold = [norm(x) for x in gold]

    if p == normalized_gold[0]:
        return "exact", 0

    aliases = ALIASES.get(p, [])

    for alias in aliases:
        if alias in normalized_gold:
            return "partial", normalized_gold.index(alias)

    for i, item in enumerate(normalized_gold[1:], 1):
        if p == item or (len(p) > 3 and p in item):
            return "partial", i

    return "incorrect", None

def save(name, rows):
    if not rows:
        return
    with (RESULTS / name).open(
        "w", newline="", encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

with (RESULTS / "event_matching.csv").open(
    encoding="utf-8"
) as f:
    matches = list(csv.DictReader(f))

rows = []

for persona in PERSONAS:
    gt = json.loads(
        (BASE / "ground_truth" / f"{persona}.json").read_text()
    )
    extracted = json.loads(
        (BASE / "extracted" / f"{persona}.json").read_text()
    )["events"]

    for match in matches:
        if match["persona"] != persona:
            continue
        if match["match"] == "no_match":
            continue

        gold_id = int(match["gold_id"])
        ext_id = int(match["extracted_id"])

        gold = gt[f"event{gold_id}"]
        pred = extracted[ext_id - 1]

        # Location evaluation
        gold_location = gold.get("where", [])
        if not isinstance(gold_location, list):
            gold_location = [gold_location]

        pred_location = pred.get("where")
        loc_quality, loc_level = location_quality(
            pred_location, gold_location
        )

        # Time evaluation
        gold_times = gold.get("when", [])
        if not isinstance(gold_times, list):
            gold_times = [gold_times]

        target_time = (
            parse_time(gold_times[0]) if gold_times else None
        )
        predicted_time = parse_time(pred.get("when"))

        time_error = None
        if target_time is not None and predicted_time is not None:
            time_error = abs(predicted_time - target_time)
            time_error = min(time_error, 1440 - time_error)

        if time_error is None:
            time_quality = "not_evaluable"
        elif time_error == 0:
            time_quality = "exact"
        elif time_error <= 15:
            time_quality = "approximate"
        else:
            time_quality = "incorrect"

        # Duration evaluation
        gold_duration = parse_duration(gold.get("how_long"))
        pred_duration = parse_duration(
            pred.get("how_long"),
            pred.get("how_long_unit")
        )

        duration_error = None
        if gold_duration is not None and pred_duration is not None:
            duration_error = abs(gold_duration - pred_duration)

        if duration_error is None:
            duration_quality = "missing"
        elif duration_error == 0:
            duration_quality = "exact"
        else:
            duration_quality = "incorrect"

        rows.append({
            "persona": persona,
            "gold_id": gold_id,
            "extracted_id": ext_id,
            "event_match": match["match"],
            "gold_location": " | ".join(map(str, gold_location)),
            "predicted_location": pred_location,
            "location_quality": loc_quality,
            "location_specificity_level": loc_level,
            "gold_time": gold_times[0] if gold_times else None,
            "predicted_time": pred.get("when"),
            "time_error_minutes": time_error,
            "time_quality": time_quality,
            "gold_duration_minutes": gold_duration,
            "predicted_duration_minutes": pred_duration,
            "duration_error_minutes": duration_error,
            "duration_quality": duration_quality
        })

save("specificity_details.csv", rows)

print("\n=== SPECIFICITY EVALUATION ===")

for persona in PERSONAS:
    subset = [r for r in rows if r["persona"] == persona]
    print(f"\n{persona.upper()}")

    for field in [
        "location_quality",
        "time_quality",
        "duration_quality"
    ]:
        counts = {}
        for r in subset:
            key = r[field]
            counts[key] = counts.get(key, 0) + 1

        print(field, counts)

    errors = [
        r["time_error_minutes"] for r in subset
        if r["time_error_minutes"] is not None
    ]

    if errors:
        print("Mean time error:", round(sum(errors) / len(errors), 2), "minutes")

print("\nTotal matched events:", len(rows))
print("Detailed results saved to:")
print(RESULTS / "specificity_details.csv")
