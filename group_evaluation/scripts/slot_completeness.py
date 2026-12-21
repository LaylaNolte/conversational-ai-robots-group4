import json
import csv
import re
from pathlib import Path

base = Path("group_evaluation")
output = base / "results"

slots = ["where", "when", "with_whom", "how_long"]

def filled(value):
    if value is None:
        return False

    if isinstance(value, str):
        return value.strip().lower() not in {
            "", "none", "null", "unknown", "n/a"
        }

    if isinstance(value, (list, dict)):
        return bool(value)

    return True

def valid_time(value):
    return (
        isinstance(value, str)
        and re.fullmatch(
            r"(?:[01]\d|2[0-3]):[0-5]\d",
            value
        ) is not None
    )

def valid_duration(value):
    return type(value) is int and value > 0

rows = []
validity_rows = []
all_events = []

for persona in ["jan", "marieke", "kofi"]:

    data = json.loads(
        (base / "extracted" / f"{persona}.json").read_text()
    )

    events = data.get("events", data) if isinstance(data, dict) else data

    all_events.extend(events)

    print(f"\n=== {persona.upper()} ===")

    for slot in slots:
        count = sum(filled(e.get(slot)) for e in events)

        row = {
            "persona": persona,
            "slot": slot,
            "filled": count,
            "total": len(events),
            "completeness": round(count / len(events), 4)
        }

        rows.append(row)

        print(
            f"{slot:12s}: {count}/{len(events)} "
            f"({count / len(events):.2%})"
        )

    for slot, validator in [
        ("when", valid_time),
        ("how_long", valid_duration)
    ]:
        count = sum(validator(e.get(slot)) for e in events)

        validity_rows.append({
            "persona": persona,
            "slot": slot,
            "valid": count,
            "total": len(events),
            "validity": round(count / len(events), 4)
        })

        print(
            f"Valid {slot}: {count}/{len(events)} "
            f"({count / len(events):.2%})"
        )

    print("Non-empty duration values:")

    for i, event in enumerate(events, 1):
        value = event.get("how_long")

        if filled(value):
            print(
                f"  Event {i}: {value!r} "
                f"({type(value).__name__})"
            )

print("\n=== OVERALL ===")

for slot in slots:
    count = sum(
        filled(e.get(slot)) for e in all_events
    )

    rows.append({
        "persona": "overall",
        "slot": slot,
        "filled": count,
        "total": len(all_events),
        "completeness": round(count / len(all_events), 4)
    })

    print(
        f"{slot:12s}: {count}/{len(all_events)} "
        f"({count / len(all_events):.2%})"
    )

for slot, validator in [
    ("when", valid_time),
    ("how_long", valid_duration)
]:
    count = sum(
        validator(e.get(slot)) for e in all_events
    )

    validity_rows.append({
        "persona": "overall",
        "slot": slot,
        "valid": count,
        "total": len(all_events),
        "validity": round(count / len(all_events), 4)
    })

    print(
        f"Valid {slot}: {count}/{len(all_events)} "
        f"({count / len(all_events):.2%})"
    )

total_filled = sum(
    filled(e.get(slot))
    for e in all_events
    for slot in slots
)

total_slots = len(all_events) * len(slots)

print(
    f"\nOverall slot completeness: "
    f"{total_filled}/{total_slots} "
    f"({total_filled / total_slots:.2%})"
)

for filename, records in [
    ("slot_completeness.csv", rows),
    ("slot_validity.csv", validity_rows)
]:
    with (output / filename).open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=records[0].keys()
        )
        writer.writeheader()
        writer.writerows(records)

print("\nResults saved to:", output)
