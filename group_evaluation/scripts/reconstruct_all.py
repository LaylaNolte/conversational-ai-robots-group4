import json
import csv
from pathlib import Path
from collections import Counter

root = Path("individual_evaluation")
output = Path("group_evaluation/results")
output.mkdir(parents=True, exist_ok=True)

scenarios = {
    "jan": "group4-1-81f0ac43-55f6-4a8f-8ae9-2913a3c7e5b2",
    "marieke": "group4-2-5ee9f270-42e0-4e1b-9364-32ec057a6025",
    "kofi": "group4-3-1a8ab9bf-0f0b-4a27-94f0-c883665f06dc"
}

summary = []

for persona, scenario_name in scenarios.items():

    scenario = root / "raw_data" / scenario_name

    audio = json.loads(
        (scenario / "audio.json").read_text()
    )
    texts = json.loads(
        (scenario / "text.json").read_text()
    )
    transcripts = json.loads(
        (root / "transcripts" / f"{scenario_name}.json").read_text()
    )

    lookup = {
        Path(t["file"]).name: t["text"]
        for t in transcripts
    }

    records = []

    for signal in audio:
        files = signal.get("files") or []
        filename = Path(files[0]).name if files else ""

        if not files:
            print(f"Warning: {persona} audio signal without file: {signal['id']}")

        records.append({
            "start": signal["time"]["start"],
            "end": signal["time"]["end"],
            "speaker": "Human_candidate",
            "text": lookup.get(filename, "").strip(),
            "source": "Whisper",
            "signal_id": signal["id"],
            "file": filename
        })

    for signal in texts:
        agents = [
            str(a.get("value", ""))
            for m in signal.get("mentions", [])
            for a in m.get("annotations", [])
            if a.get("type") == "ConversationalAgent"
        ]

        records.append({
            "start": signal["time"]["start"],
            "end": signal["time"]["end"],
            "speaker": " / ".join(sorted(set(agents))) if agents else "Unknown",
            "text": signal.get("text", "").strip(),
            "source": "EMISSOR",
            "signal_id": signal["id"],
            "file": ""
        })

    records.sort(key=lambda r: r["start"])
    origin = records[0]["start"]

    for i, record in enumerate(records, 1):
        record["index"] = i
        record["seconds"] = round(
            (record["start"] - origin) / 1000, 2
        )

    (output / f"{persona}_timeline.json").write_text(
        json.dumps(records, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    with (output / f"{persona}_timeline.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)

    lines = [
        f'{r["index"]:03d} | {r["seconds"]:8.2f}s | '
        f'{r["speaker"]}: {r["text"] or "[EMPTY TRANSCRIPT]"}'
        for r in records
    ]

    (output / f"{persona}_timeline.txt").write_text(
        "\n".join(lines), encoding="utf-8"
    )

    robots = [
        r for r in records
        if r["speaker"] == "LEOLANI" and r["text"]
    ]

    humans = [
        r for r in records
        if r["source"] == "Whisper"
    ]

    breakfast = sum(
        "what did you do after breakfast" in r["text"].lower()
        for r in robots
    )

    duration = round(
        (max(r["end"] for r in records if r["end"] is not None) - origin) / 60000, 2
    )

    row = {
        "persona": persona,
        "duration_minutes": duration,
        "total_records": len(records),
        "robot_utterances": len(robots),
        "audio_fragments": len(humans),
        "nonempty_transcripts": sum(bool(r["text"]) for r in humans),
        "empty_transcripts": sum(not r["text"] for r in humans),
        "breakfast_repetitions": breakfast,
        "breakfast_percentage": round(
            100 * breakfast / len(robots), 2
        ) if robots else 0
    }

    summary.append(row)

    print(f"\n=== {persona.upper()} ===")

    for key, value in row.items():
        print(f"{key}: {value}")

    print("Speakers:", dict(Counter(
        r["speaker"] for r in records
    )))

    print("Most frequent robot utterances:")
    for text, count in Counter(
        r["text"] for r in robots
    ).most_common(5):
        print(f"  {count}x {text}")

with (output / "conversation_summary.csv").open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=summary[0].keys())
    writer.writeheader()
    writer.writerows(summary)

print("\nAll timelines and summaries saved to:", output)
