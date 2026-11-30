# Group 4 – Installation and Setup Guide

## 1. Required software

- Git
- Python 3.11
- Docker Desktop
- llama.cpp
- Homebrew (for macOS)

## 2. Download the course repository

cd ~
git clone --branch 2026 https://github.com/cltl/ma-communicative-robots.git
cd ma-communicative-robots

## 3. Install Python dependencies

python3.11 -m venv .venv311
source .venv311/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
python -m pip check

## 4. Download our group repository

cd ~
git clone https://github.com/LaylaNolte/conversational-ai-robots-group4.git

## 5. Copy our adaptive agent

cp ~/conversational-ai-robots-group4/agent/*.py ~/ma-communicative-robots/src/cltl/demo_chatbot/

## 6. Start the local language model

Install llama.cpp on macOS:

brew install llama.cpp

Start the model:

llama-server -hf Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M --port 8080 -c 4096

Keep this terminal open.

## 7. Run the agents

Open another terminal:

cd ~/ma-communicative-robots
source .venv311/bin/activate

Hour-by-hour baseline:

python -m src.cltl.demo_chatbot.day_interviewer

Part-of-day baseline:

python -m src.cltl.demo_chatbot.day_interviewer --part-of-day

Our adaptive agent:

python -m src.cltl.demo_chatbot.adaptive_day_interviewer

Type done to end an interview.

The adaptive prototype has a known termination bug
that still needs to be fixed.

Collected events are stored in data/collected_days.

## 8. Simulated user

python -m src.cltl.simulated_user.simulated_user --day data/example_days/day1_emma_student.json --part-of-day --max-events 5

Results are stored in data/simulated_days.

## 9. Task evaluation

python -m src.cltl.task_evaluation.day_evaluation --key data/example_days/day1_emma_student.json --collected PATH_TO_COLLECTED_JSON

Replace PATH_TO_COLLECTED_JSON with the actual file.

## 10. Leolani and multimodal components

Official repositories:

https://github.com/leolani/cltl-apps
https://github.com/leolani/cltl-custom-llm
https://github.com/leolani/cltl-custom-vlm-object-recognition

The Docker deployment, ELIZA interface and VLM
integration have been tested successfully.

The custom LLM component has been installed,
but its integration is not yet verified.

Vision model tested:

llama-server -hf Qwen/Qwen3-VL-2B-Instruct-GGUF:Q4_K_M --port 9009 -c 4096 -ngl all

## 11. Important memory warning

Do NOT run Docker, the text model and the vision
model simultaneously on an 8 GB MacBook Air.

This combination caused a system crash.

Run components separately for local development.
Investigate university server access for the
complete multimodal deployment.

## 12. Remaining work

- Complete Leolani integration
- Improve our adaptive agent
- Add photo-based interviewing
- Test speech input and output
- Test on the physical robot
- Run experiments with personas
- Perform final task and dialogue evaluations

## 13. Collaboration

Keep credentials, personal conversations, virtual
environments and model files out of GitHub.

The original course repository is downloaded
separately because redistribution permission
has not been confirmed.

All current results are preliminary technical
tests, not final experimental results.
