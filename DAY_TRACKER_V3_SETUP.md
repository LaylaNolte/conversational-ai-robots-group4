# Day Tracker V3 – Leolani Integration

## Overview

This version integrates the day reconstruction agent
into the official cltl-custom-llm service.

The LLM extracts activities from the latest user message.
Python maintains the event memory and merges updates.

## Installation

Follow SCENARIO_B_SETUP.md to configure Scenario B.

From the group repository, copy the tracker:

    cp agent/day_tracker_v3.py ~/cltl-custom-llm/src/cltl/llm/day_tracker.py

In cltl-custom-llm/src/cltl/llm/service.py:

1. Add the import:

    from cltl.llm.day_tracker import DayTracker

2. In the service constructor, add:

    self._day_tracker = DayTracker()

3. Replace the regular LLM response call with:

    response = self._day_tracker.respond(text, scenario_id)

Keep the existing event bus, publishing logic and
object recognition handling unchanged.

Restart the custom LLM service.

## Tested model

Qwen2.5-1.5B-Instruct-GGUF:Q4_K_M

Endpoint:
http://localhost:8080/v1/chat/completions

## Output

Records are stored in:

    ~/cltl-custom-llm/collected_days_v3/

Each scenario has a separate JSON file.

## Test results

Two tests were completed on December 8, 2026:

- Standalone Python test
- Integrated Leolani ChatUI test

Both retained all six expected activities.
The standalone event count was 4, 6, 6.

The gym event was updated with 15:00 and 60 minutes
without creating a duplicate.

Raw results are available in test_results/.

## Known limitations

- The model sometimes invents times and locations.
- Explicit information such as "alone" can be missed.
- Similar activity names may be incorrectly merged.
- Follow-up questions lack full conversation context.
- The official course JSON schema is not yet implemented.
- Multimodal integration has not been tested with V3.
- Physical robot evaluation is still pending.
- Results are preliminary, not a full evaluation.

No server credentials are included in this repository.
