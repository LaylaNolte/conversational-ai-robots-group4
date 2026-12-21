from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

base = Path("group_evaluation")
results = base / "results"
figures = base / "figures"
figures.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.size": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "pdf.fonttype": 42
})

# Figure 1: Event extraction performance

df = pd.read_csv(results / "event_metrics.csv")

personas = ["jan", "marieke", "kofi", "overall"]
metrics = ["precision", "recall", "f1"]

fig, axes = plt.subplots(
    1, 3, figsize=(11, 3.6), sharey=True
)

x = np.arange(len(personas))
width = 0.35

for ax, metric in zip(axes, metrics):

    for method, offset, color in [
        ("strict", -width/2, "#356A96"),
        ("relaxed", width/2, "#91B8D5")
    ]:
        values = (
            df[df["method"] == method]
            .set_index("persona")
            .loc[personas, metric] * 100
        )

        bars = ax.bar(
            x + offset, values, width,
            label=method.capitalize(),
            color=color
        )

        ax.bar_label(
            bars, fmt="%.1f", fontsize=7,
            padding=2
        )

    ax.set_title(metric.upper() if metric == "f1"
                 else metric.capitalize())

    ax.set_xticks(x)
    ax.set_xticklabels(
        [p.capitalize() for p in personas],
        rotation=25
    )

    ax.set_ylim(0, 100)
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)

axes[0].set_ylabel("Percentage (%)")
axes[2].legend(frameon=False, loc="upper right")

fig.tight_layout()
fig.savefig(
    figures / "event_extraction_performance.pdf",
    bbox_inches="tight"
)
plt.close(fig)

# Figure 2: Semantic role performance

complete = pd.read_csv(
    results / "slot_completeness.csv"
)

correct = pd.read_csv(
    results / "slot_correctness_summary.csv"
)

complete = complete[
    complete["persona"] == "overall"
].set_index("slot")

correct = correct[
    correct["persona"] == "overall"
].set_index("slot")

a = complete.loc[
    ["where", "when", "with_whom", "how_long"],
    "completeness"
].values * 100

b = correct.loc[
    ["where", "when_exact", "with_whom", "how_long"],
    "correctness"
].values * 100

fig, ax = plt.subplots(figsize=(7, 4))

x = np.arange(4)

bars1 = ax.bar(
    x - width/2, a, width,
    label="Completeness (82 extractions)",
    color="#AAB8C5"
)

bars2 = ax.bar(
    x + width/2, b, width,
    label="Correctness (strict matches)",
    color="#356A96"
)

ax.bar_label(bars1, fmt="%.1f", padding=3)
ax.bar_label(bars2, fmt="%.1f", padding=3)

ax.set_xticks(x)
ax.set_xticklabels([
    "Where", "When (exact)",
    "With whom", "How long"
])

ax.set_ylabel("Percentage (%)")
ax.set_ylim(0, 120)
ax.legend(frameon=False, loc="upper right")
ax.grid(axis="y", alpha=0.2)
ax.set_axisbelow(True)

fig.tight_layout()
fig.savefig(
    figures / "semantic_role_performance.pdf",
    bbox_inches="tight"
)
plt.close(fig)

# Figure 3: Conversational repetition

df = pd.read_csv(
    results / "conversation_summary.csv"
).set_index("persona")

df = df.loc[["jan", "marieke", "kofi"]]

counts = df["breakfast_repetitions"].values
totals = df["robot_utterances"].values

percentages = counts / totals * 100
overall = counts.sum() / totals.sum() * 100

fig, ax = plt.subplots(figsize=(6, 3.8))

bars = ax.bar(
    ["Jan", "Marieke", "Kofi", "Overall"],
    list(percentages) + [overall],
    color=["#356A96"] * 3 + ["#667788"]
)

ax.bar_label(
    bars, fmt="%.1f%%", padding=4
)

ax.set_ylabel("Percentage of robot utterances")
ax.set_ylim(0, 100)
ax.grid(axis="y", alpha=0.2)
ax.set_axisbelow(True)

fig.tight_layout()
fig.savefig(
    figures / "conversation_repetition.pdf",
    bbox_inches="tight"
)
plt.close(fig)

print("\n=== GENERATED FIGURES ===")

for path in sorted(figures.glob("*.pdf")):
    print(f"{path.name}: {path.stat().st_size} bytes")
