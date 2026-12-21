import json
import csv
import re
from pathlib import Path
from statistics import mean, median

base = Path("group_evaluation")
output = base / "results"

# Manual semantic annotations by ground-truth ID.
# 1 = correct, 0 = incorrect, None = not applicable.

locations = {
    "jan": {
        3:1, 4:1, 5:1, 7:0, 8:0, 12:1,
        13:1, 14:0, 17:1, 18:1, 19:1, 20:0
    },
    "marieke": {
        3:1, 4:1, 9:1, 10:1, 12:0,
        17:1, 18:0, 19:1, 20:0
    },
    "kofi": {
        3:1, 7:0, 8:0, 12:0, 14:0,
        15:0, 17:1, 18:1, 19:1, 20:1
    }
}

companions = {
    "jan": {
        3:0, 4:0, 5:0, 7:0, 8:0, 12:0,
        13:0, 14:1, 17:0, 18:0, 19:1, 20:0
    },
    "marieke": {
        3:0, 4:1, 9:0, 10:None, 12:None,
        17:0, 18:0, 19:0, 20:0
    },
    "kofi": {
        3:0, 7:0, 8:None, 12:0, 14:None,
        15:0, 17:0, 18:0, 19:1, 20:0
    }
}

def load_events(path):
    data = json.loads(path.read_text())

    if isinstance(data, dict):
        data = data.get("events", data)

    if isinstance(data, dict):
        return [
            value for value in data.values()
            if isinstance(value, dict)
            and "event_label" in value
        ]

    return data

def minutes(value):
    if not isinstance(value, str):
        return None

    value = value.strip().lower()

    if re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
        h, m = map(int, value.split(":"))
        return h * 60 + m

    match = re.fullmatch(r"(\d{1,2}) o'clock", value)

    if match:
        return int(match.group(1)) * 60

    return None

def save_csv(filename, rows):
    with (output / filename).open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=rows[0].keys()
        )
        writer.writeheader()
        writer.writerows(rows)

with (output / "event_matching.csv").open() as f:
    matches = list(csv.DictReader(f))

rows = []
summary = []
saturation = []

for persona in ["jan", "marieke", "kofi"]:

    gold = load_events(
        base / "ground_truth" / f"{persona}.json"
    )

    extracted = load_events(
        base / "extracted" / f"{persona}.json"
    )

    for match in matches:

        if match["persona"] != persona:
            continue

        if match["match"] != "strict":
            continue

        gid = int(match["gold_id"])
        eid = int(match["extracted_id"])

        g = gold[gid - 1]
        e = extracted[eid - 1]

        gt = minutes(g["when"][0])
        et = minutes(e.get("when"))

        assert gt is not None, (
            persona, gid, g["when"]
        )

        error = abs(gt - et) if et is not None else None

        duration = e.get("how_long")

        rows.append({
            "persona": persona,
            "gold_id": gid,
            "extracted_id": eid,
            "activity": g["event_label"],
            "where": locations[persona][gid],
            "when_exact": int(error == 0),
            "when_approximate": int(
                error is not None and error <= 30
            ),
            "with_whom": companions[persona][gid],
            "how_long": int(
                type(duration) is int
                and duration == g["how_long"]
            ),
            "time_error_minutes": error
        })

assert len(rows) == 31

exact_slots = [
    "where", "when_exact", "with_whom", "how_long"
]

approx_slots = [
    "where", "when_approximate", "with_whom", "how_long"
]

for persona in ["jan", "marieke", "kofi", "overall"]:

    subset = [
        r for r in rows
        if persona == "overall"
        or r["persona"] == persona
    ]

    print(f"\n=== {persona.upper()} ===")

    for slot in [
        "where", "when_exact", "when_approximate",
        "with_whom", "how_long"
    ]:

        values = [
            r[slot] for r in subset
            if r[slot] is not None
        ]

        correct = sum(values)
        total = len(values)

        summary.append({
            "persona": persona,
            "slot": slot,
            "correct": correct,
            "total": total,
            "correctness": round(correct / total, 4)
        })

        print(
            f"{slot:18s}: {correct}/{total} "
            f"({correct / total:.2%})"
        )

    for method, slots in [
        ("exact", exact_slots),
        ("approximate", approx_slots)
    ]:

        values = [
            r[slot]
            for r in subset
            for slot in slots
            if r[slot] is not None
        ]

        correct = sum(values)
        total = len(values)

        print(
            f"Conditional {method}: "
            f"{correct}/{total} "
            f"({correct / total:.2%})"
        )

        # Fixed four-slot denominator across all gold events.
        # Unmatched events and absent slots receive no credit.

        n_gold = 60 if persona == "overall" else 20
        denominator = n_gold * 4

        saturation.append({
            "persona": persona,
            "method": method,
            "strict_matches": len(subset),
            "correct_slots": correct,
            "conditional_total": total,
            "conditional_correctness": round(
                correct / total, 4
            ),
            "all_gold_slots": denominator,
            "conservative_four_slot_saturation": round(
                correct / denominator, 4
            )
        })

        print(
            f"Conservative four-slot saturation ({method}): "
            f"{correct}/{denominator} "
            f"({correct / denominator:.2%})"
        )

    errors = [
        r["time_error_minutes"] for r in subset
        if r["time_error_minutes"] is not None
    ]

    print(f"Mean time error: {mean(errors):.2f} min")
    print(f"Median time error: {median(errors):.2f} min")

save_csv("slot_correctness.csv", rows)
save_csv("slot_correctness_summary.csv", summary)
save_csv("saturation.csv", saturation)

print("\nResults saved to:", output)
