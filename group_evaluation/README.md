# Group 4 - Day Tracker Evaluation

Conversational AI and Robots, Vrije Universiteit Amsterdam, 2026.

## Overview

This directory contains the evaluation code, aggregate results
and figures for the three experimental personas:
Jan, Marieke and Kofi.

The reported evaluation concerns Day Tracker V3.
Day Tracker V4 is a subsequent implementation and is not
evaluated by these results.

## Evaluation scripts

| Script | Purpose |
|---|---|
| reconstruct_all.py | Reconstruct conversational timelines |
| event_matching.py | Strict and relaxed semantic event matching |
| slot_completeness.py | Semantic slot completeness and validity |
| slot_correctness.py | Slot correctness and knowledge saturation |
| role_evaluation.py | Participant and semantic role evaluation |
| specificity_evaluation.py | Location, time and duration specificity |
| plot_results.py | Main evaluation figures |
| plot_extended_results.py | Extended evaluation figures |

## Reproduction

The scripts were developed using Python 3.11 in the
ma-communicative-robots course repository (2026 branch).

Install the course dependencies and ensure that pandas,
numpy and matplotlib are available.

Place the group_evaluation directory inside the course
repository and restore the corresponding input data from
the separately submitted data archive.

Run the scripts from the course repository root in this order:

1. reconstruct_all.py
2. event_matching.py
3. slot_completeness.py
4. slot_correctness.py
5. role_evaluation.py
6. specificity_evaluation.py
7. plot_results.py
8. plot_extended_results.py

## Results

The evaluation covers 60 reference events and 82 extracted events.

Strict event matching:
- Precision: 37.80%
- Recall: 51.67%
- F1-score: 43.66%

Relaxed event matching:
- Precision: 46.34%
- Recall: 63.33%
- F1-score: 53.52%

## Methodological limitations

Manual semantic matching was used because the agent output
schema differed from the official evaluation schema.

The evaluation preserves the original extracted events.
Manual matching decisions were not independently validated
by multiple annotators.

Coreference scoring was not possible because explicit
coreference chains were not produced.

Some supplementary audits were performed interactively
rather than through standalone scripts.

## Data availability and privacy

Raw recordings, transcripts, reference annotations,
original extracted events and detailed event-level results
are excluded from this repository.

These materials are intended for separate course submission.

The results and figures directories contain aggregate
evaluation outputs.
