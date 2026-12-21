from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

BASE = Path("group_evaluation")
RESULTS = BASE / "results"
FIGURES = BASE / "figures"
FIGURES.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "pdf.fonttype": 42
})

PERSONAS = ["jan", "marieke", "kofi"]
COLORS = {
    "exact": "#356A96",
    "partial": "#91B8D5",
    "incorrect": "#C46B63",
    "missing": "#AAB8C5",
    "other": "#667788"
}


def finish(fig, filename):
    fig.tight_layout()
    fig.savefig(
        FIGURES / filename,
        bbox_inches="tight"
    )
    plt.close(fig)
    print("Created:", filename)


# --------------------------------------------------
# FIGURE 1: EVENT CATEGORY PERFORMANCE
# --------------------------------------------------

df = pd.read_csv(RESULTS / "event_category_metrics.csv")

fig, ax = plt.subplots(figsize=(10, 5))

x = np.arange(len(df))
width = 0.36

strict = df["strict_recall"].values * 100
relaxed = df["relaxed_recall"].values * 100

b1 = ax.bar(
    x - width/2, strict, width,
    label="Strict recall",
    color=COLORS["exact"]
)

b2 = ax.bar(
    x + width/2, relaxed, width,
    label="Relaxed recall",
    color=COLORS["partial"]
)

ax.set_xticks(x)
ax.set_xticklabels(
    df["event_type"],
    rotation=40,
    ha="right"
)
ax.set_ylabel("Recall (%)")
ax.set_ylim(0, 115)
ax.set_title("Event Extraction by Category")
ax.legend(frameon=False)
ax.grid(axis="y", alpha=0.2)
ax.set_axisbelow(True)

finish(fig, "event_category_performance.pdf")


# --------------------------------------------------
# FIGURE 2: PARTICIPANT EXTRACTION
# --------------------------------------------------

df = pd.read_csv(RESULTS / "role_metrics.csv")
df = df[
    (df["role"] == "with_whom")
    & (df["status"] == "evaluated")
]

fig, ax = plt.subplots(figsize=(8, 4.5))

x = np.arange(len(df))
width = 0.19

for i, (column, label, color) in enumerate([
    ("exact", "Exact", COLORS["exact"]),
    ("partial", "Partial", COLORS["partial"]),
    ("missing", "Missing", COLORS["missing"]),
    ("false_positive", "False positives", COLORS["incorrect"])
]):
    bars = ax.bar(
        x + (i - 1.5) * width,
        df[column],
        width,
        label=label,
        color=color
    )
    ax.bar_label(bars, padding=2, fontsize=8)

ax.set_xticks(x)
ax.set_xticklabels([p.capitalize() for p in df["persona"]])
ax.set_ylabel("Number of entities")
ax.set_title("Participant Extraction Performance")
ax.legend(frameon=False, ncol=2)
ax.grid(axis="y", alpha=0.2)
ax.set_axisbelow(True)

finish(fig, "participant_extraction.pdf")


# --------------------------------------------------
# FIGURE 3: LOCATION SPECIFICITY
# --------------------------------------------------

df = pd.read_csv(RESULTS / "specificity_details.csv")

location = (
    df.groupby(["persona", "location_quality"])
    .size()
    .unstack(fill_value=0)
    .reindex(PERSONAS, fill_value=0)
)

fig, ax = plt.subplots(figsize=(7, 4.5))

bottom = np.zeros(len(location))

for category, label, color in [
    ("partial", "Partial", COLORS["partial"]),
    ("incorrect", "Incorrect", COLORS["incorrect"]),
    ("not_evaluable", "Not evaluable", COLORS["missing"]),
    ("exact", "Exact", COLORS["exact"])
]:
    if category in location.columns:
        values = location[category].values
        ax.bar(
            [p.capitalize() for p in location.index],
            values,
            bottom=bottom,
            label=label,
            color=color
        )
        bottom += values

ax.set_ylabel("Number of matched events")
ax.set_title("Location Specificity")
ax.legend(frameon=False)
ax.grid(axis="y", alpha=0.2)
ax.set_axisbelow(True)

finish(fig, "location_specificity.pdf")


# --------------------------------------------------
# FIGURE 4: TEMPORAL ACCURACY
# --------------------------------------------------

df = pd.read_csv(RESULTS / "specificity_details.csv")

df["time_error_minutes"] = pd.to_numeric(
    df["time_error_minutes"],
    errors="coerce"
)

fig, ax = plt.subplots(figsize=(7, 4.5))

data = [
    df.loc[
        (df["persona"] == p)
        & df["time_error_minutes"].notna(),
        "time_error_minutes"
    ].values
    for p in PERSONAS
]

ax.boxplot(
    data,
    tick_labels=[p.capitalize() for p in PERSONAS],
    showmeans=True
)

ax.set_ylabel("Absolute time error (minutes)")
ax.set_title("Temporal Reconstruction Error")
ax.grid(axis="y", alpha=0.2)
ax.set_axisbelow(True)

finish(fig, "temporal_accuracy.pdf")


# --------------------------------------------------
# FIGURE 5: DURATION EXTRACTION
# --------------------------------------------------

df = pd.read_csv(RESULTS / "specificity_details.csv")

duration = (
    df.groupby(["persona", "duration_quality"])
    .size()
    .unstack(fill_value=0)
    .reindex(PERSONAS, fill_value=0)
)

fig, ax = plt.subplots(figsize=(7, 4.5))

bottom = np.zeros(len(duration))

for category, label, color in [
    ("exact", "Exact", COLORS["exact"]),
    ("incorrect", "Incorrect", COLORS["incorrect"]),
    ("missing", "Missing", COLORS["missing"])
]:
    if category in duration.columns:
        values = duration[category].values
        ax.bar(
            [p.capitalize() for p in duration.index],
            values,
            bottom=bottom,
            label=label,
            color=color
        )
        bottom += values

ax.set_ylabel("Number of matched events")
ax.set_title("Duration Extraction Performance")
ax.legend(frameon=False)
ax.grid(axis="y", alpha=0.2)
ax.set_axisbelow(True)

finish(fig, "duration_extraction.pdf")


print("\n=== ALL EXTENDED FIGURES ===")

for file in sorted(FIGURES.glob("*.pdf")):
    print(f"{file.name}: {file.stat().st_size:,} bytes")
