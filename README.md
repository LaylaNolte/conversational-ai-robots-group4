# Conversational AI and Robots – Group 4

VU Amsterdam | 2026–2027
Group members: Zoë, Layla and Britt

## Project goal

Develop a multimodal conversational agent that
reconstructs a person's day as structured JSON,
balancing completeness and conversational efficiency.

## Current progress

Successfully tested locally:
- Python 3.11 and project dependencies
- Local Qwen 2.5 3B language model
- Leolani Docker deployment
- ELIZA chat interface
- Hour-by-hour baseline
- Part-of-day baseline
- Adaptive agent prototypes V1 and V2
- JSON event storage
- Simulated user
- Task evaluation
- Qwen3-VL 2B vision model
- Vision model integration with Leolani

## Repository structure

agent/
    adaptive_day_interviewer.py
    adaptive_day_interviewer_v1.py
    adaptive_day_interviewer_v2.py

test_results/
    Preliminary conversations and evaluation results

GROUP_SETUP.md
    Installation and startup instructions

## Adaptive agent

V1 extracts events from the conversation history.
V2 uses incremental extraction and persistent
event memory to improve speed and prevent
previously extracted events from disappearing.

Both versions are preliminary prototypes.

## Technical limitations

Running Docker, the LLM and the VLM simultaneously
caused an 8 GB MacBook Air to crash.

The individual components work, but the complete
multimodal setup requires further testing.
We should investigate using the university server.

## Next steps

- Complete the LLM integration with Leolani
- Investigate university server access
- Improve event and role extraction
- Improve dialogue and memory management
- Fix conversation termination
- Integrate photo-based interviewing
- Test speech input and output
- Test the agent on the physical robot
- Conduct experiments with test personas
- Compare against both baseline agents
- Complete individual dialogue evaluations
- Write the final reports

## Original course repository

https://github.com/cltl/ma-communicative-robots/tree/2026

The original course code must be downloaded
separately. This repository contains our own
additions and preliminary test results.

## Update – 30 November 2026

### Working infrastructure

Scenario B has been successfully configured and tested
on an Apple Silicon MacBook Air with 8 GB RAM.

See [SCENARIO_B_SETUP.md](SCENARIO_B_SETUP.md)
for installation, startup and shutdown instructions.

### Current agent

The main adaptive_day_interviewer.py file contains
the latest V2 prototype with a fixed termination function.

V1 and the original V2 are retained for comparison.

### Latest development test

Model: Qwen 2.5 1.5B
Context: 4096 tokens

- 6 out of 8 expected activities extracted
- Average processing time: 24.5 seconds
- JSON export successful
- Basic coreference chains generated
- Interview termination successful

### Remaining development tasks

- Integrate the adaptive agent with Leolani
- Improve event classification and role extraction
- Reduce response latency
- Implement photo-based dialogue and confirmation
- Test spoken interaction
- Retrieve remote EMISSOR recordings
- Prepare test personas and ground truth
- Conduct physical robot experiments
- Perform task and conversation evaluation

The infrastructure is operational, but the final
interview system is not yet complete.

