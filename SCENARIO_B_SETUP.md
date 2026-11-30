# Group 4 – Leolani Scenario B Setup

Last updated: 30 November 2026

## 1. Architecture

We use Scenario B from Lecture 5.

Remote VU server:
- RabbitMQ event bus
- Speech recognition (ASR)
- Vision language model (VLM)
- EMISSOR infrastructure

Local laptop:
- Docker tenant containers
- ChatUI and monitoring
- Camera and microphone backend
- llama.cpp language model
- Custom LLM service
- Adaptive Day Interviewer

Do not start a local platform server or local VLM
when using Scenario B.

## 2. Prerequisites

- Git
- Docker Desktop
- Python 3.11
- Homebrew (macOS)
- VU server credentials from Canvas

The following commands are intended for macOS.
See GROUP_SETUP.md for the course repository
and agent installation instructions.

## 3. Install llama.cpp

```bash
brew install llama.cpp
```

## 4. Install Leolani tenant

```bash
cd ~
git clone https://github.com/leolani/cltl-apps.git cltl-apps-tenant
cd cltl-apps-tenant
mkdir -p config
cp templates/common/config/* templates/tenant/config/* config/
```

## 5. Configure the VU server

Download custom_server.config.zip from Canvas
(Lecture 5 / server credentials).

Extract custom_server.config and copy it to:

~/cltl-apps-tenant/config/custom.config

Protect the configuration:

```bash
chmod 600 ~/cltl-apps-tenant/config/custom.config
```

Use a unique tenant identifier for each group member,
following the course instructions and server permissions.

Never commit this configuration to GitHub.
It contains confidential credentials.

## 6. Start Docker tenant

Start Docker Desktop and wait until it is ready.

```bash
cd ~/cltl-apps-tenant

docker compose --env-file config/tenant.env \
  -f modules/backend/docker-compose.yml \
  -f modules/context/docker-compose.yml \
  -f modules/chat-ui/docker-compose.yml \
  -f modules/monitoring/docker-compose.yml \
  up -d --wait
```

All four containers should become healthy.

## 7. Start the camera and microphone backend

Open a separate Terminal:

```bash
cd ~/cltl-apps-tenant/modules/backend
./run_host_server.sh
```

Allow Terminal to access the camera and microphone
in macOS Privacy & Security settings if requested.

Keep this Terminal running when using sensors.

## 8. Start the local language model

Open a separate Terminal:

```bash
llama-server \
  -hf Qwen/Qwen2.5-1.5B-Instruct-GGUF:Q4_K_M \
  --port 8080 -c 4096 -ngl 0 -np 1
```

Check the server from another Terminal:

```bash
curl -s http://localhost:8080/health
```

Expected response:

{"status":"ok"}

This configuration was tested on an Apple Silicon
MacBook Air with 8 GB RAM.

Larger models may improve extraction quality,
but require more memory. Running Docker and two
local models simultaneously previously caused a crash.

## 9. Install the custom LLM service

```bash
cd ~
git clone https://github.com/leolani/cltl-custom-llm.git
cd cltl-custom-llm

python3.11 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
python -m pip check
```

Update the model in config/custom.config:

```bash
sed -i '' 's/Qwen2.5-7B-Instruct-GGUF/Qwen2.5-1.5B-Instruct-GGUF/g' config/custom.config
```

The LLM host should be http://localhost:8080.

## 10. Start the custom LLM service

Open a separate Terminal:

```bash
cd ~/cltl-custom-llm
source .venv/bin/activate

python - <<'PY'
import configparser
import os
import sys

config = configparser.ConfigParser(interpolation=None)
config.read(os.path.expanduser(
    "~/cltl-apps-tenant/config/custom.config"
))

os.environ["CLTL_AMQP_URL"] = config["cltl.event.kombu"]["server"]
os.environ["CLTL_TENANT"] = config["cltl.event.kombu"]["tenant"]

os.execv(sys.executable, [sys.executable, "src/main.py"])
PY
```

WARNING: The service may print confidential connection
credentials in its logs. Do not share raw startup logs.

## 11. Open Leolani

Open:

http://localhost:8003/chatui/static/chat.html

Test:
- Ask a simple question.
- Introduce yourself.
- Ask a follow-up that requires conversation memory.
- Upload a photo and ask "What do you see?"
- Enable the live camera and check monitoring.

The standard LLM service should respond through Leolani.

## 12. Run our Adaptive Day Interviewer separately

Follow GROUP_SETUP.md to install the course repository
and copy our agent files into it.

With llama-server running:

```bash
cd ~/ma-communicative-robots
source .venv311/bin/activate
python -m src.cltl.demo_chatbot.adaptive_day_interviewer
```

Type "done" to finish the interview.

Results are saved in:

data/collected_days/

The Adaptive Day Interviewer currently runs independently
of Leolani. Integration with the custom LLM service
is the next development task.

## 13. Current test results

Tested successfully:
- VU event bus connection
- Docker tenant
- Standard LLM conversation
- Short-term conversation memory
- Remote VLM and uploaded photos
- Live camera and object recognition
- Audio output
- Standalone baseline agents
- Standalone adaptive agent
- JSON export and basic coreference chains
- Simulated user and task evaluation

Still to complete:
- Adaptive agent integration with Leolani
- Deliberate spoken ASR test
- Better event and role extraction
- Faster response times
- Photo-based interview strategy
- Remote EMISSOR data retrieval
- Conversation evaluation
- Physical robot experiments

Latest 1.5B adaptive agent test:
- 6 of 8 expected activities extracted
- First response: 31.7 seconds
- Second response: 17.3 seconds
- Average processing time: 24.5 seconds
- JSON export and interview termination successful
- Location, time and event classification need improvement

These are preliminary development tests,
not final experimental results.

## 14. Shutdown

Stop the following processes with Ctrl+C in their
respective Terminals:

1. Custom LLM service
2. Camera and microphone backend
3. llama-server

Then stop the tenant containers:

```bash
cd ~/cltl-apps-tenant

docker compose --env-file config/tenant.env \
  -f modules/backend/docker-compose.yml \
  -f modules/context/docker-compose.yml \
  -f modules/chat-ui/docker-compose.yml \
  -f modules/monitoring/docker-compose.yml \
  stop
```

Docker Desktop can then be closed.

