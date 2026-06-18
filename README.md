# LLM Council

![llmcouncil](header.jpg)

The idea of this repo is that instead of asking a question to your favorite LLM provider (e.g. OpenAI GPT 5.1, Google Gemini 3.0 Pro, Anthropic Claude Sonnet 4.5, xAI Grok 4, eg.c), you can group them into your "LLM Council". This repo is a simple, local web app that essentially looks like ChatGPT except it uses OpenRouter to send your query to multiple LLMs, it then asks them to review and rank each other's work, and finally a Chairman LLM produces the final response.

In a bit more detail, here is what happens when you submit a query:

1. **Stage 1: First opinions**. The user query is given to all LLMs individually, and the responses are collected. The individual responses are shown in a "tab view", so that the user can inspect them all one by one.
2. **Stage 2: Review**. Each individual LLM is given the responses of the other LLMs. Under the hood, the LLM identities are anonymized so that the LLM can't play favorites when judging their outputs. The LLM is asked to rank them in accuracy and insight.
3. **Stage 3: Chairman synthesis**. By default this is **manual**: a Markdown packet (`data/chairman_packets/chairman_packet_*.md`) is exported and you paste it into Claude Desktop (or any other LLM) to act as chairman. Alternatively, set `CHAIRMAN_MODE=api` in `.env` to have a model called automatically.

## Vibe Code Alert

This project was 99% vibe coded as a fun Saturday hack because I wanted to explore and evaluate a number of LLMs side by side in the process of [reading books together with LLMs](https://x.com/karpathy/status/1990577951671509438). It's nice and useful to see multiple responses side by side, and also the cross-opinions of all LLMs on each other's outputs. I'm not going to support it in any way, it's provided here as is for other people's inspiration and I don't intend to improve it. Code is ephemeral now and libraries are over, ask your LLM to change it in whatever way you like.

## Setup

### 1. Install Dependencies

The project uses [uv](https://docs.astral.sh/uv/) for project management.

**Backend:**
```bash
uv sync
```

**Frontend:**
```bash
cd frontend
npm install
cd ..
```

### 2. Configure API Keys

Only one key is required by default:

```bash
cp .env.example .env
```

```bash
# Required: NVIDIA Build / NIM — all council models
NVIDIA_API_KEY=nvapi-...
```

Get a key at [build.nvidia.com](https://build.nvidia.com/). `.env` is gitignored — never commit keys.

**Optional — API chairman** (only if you set `CHAIRMAN_MODE=api`):

```bash
CHAIRMAN_MODE=api
CHAIRMAN_MODEL=gpt-5.5          # or any NVIDIA-hosted model
OPENAI_API_KEY=sk-...           # only if using an OpenAI model as chairman
OPENAI_MODELS=gpt-5.5           # comma-separated list routed to OpenAI
```

### 3. Manual Chairman Flow

After Stage 1 and Stage 2 run automatically, the app exports a Markdown file:

```
data/chairman_packets/chairman_packet_YYYYMMDD_HHMMSS.md
```

Open the file, copy everything, paste into **Claude Desktop** (or any LLM). The
packet contains the original question, all council answers, peer reviews with
de-anonymized model names, aggregate rankings, and a disagreement summary.

To use a different chairman label in the UI:

```bash
CHAIRMAN_MODEL_LABEL=Claude Opus 4.8 Desktop   # default
```

### 4. Configure Models (Optional)

Edit `backend/config.py`:

```python
COUNCIL_MODELS = [
    "nvidia/nemotron-3-ultra-550b-a55b",
    "deepseek-ai/deepseek-v4-pro",
    "moonshotai/kimi-k2.6",
    "z-ai/glm-5.1",
    "mistralai/mistral-medium-3.5-128b",
]

CHAIRMAN_MODE = "manual"                  # or "api"
CHAIRMAN_MODEL_LABEL = "Claude Opus 4.8 Desktop"
```

## Running the Application

**Option 1: Use the start script**
```bash
./start.sh
```

**Option 2: Run manually**

Terminal 1 (Backend):
```bash
uv run python -m backend.main
```

Terminal 2 (Frontend):
```bash
cd frontend
npm run dev
```

Then open http://localhost:5173 in your browser.

## Tech Stack

- **Backend:** FastAPI (Python 3.10+), async httpx, NVIDIA NIM (OpenAI-compatible API)
- **Frontend:** React + Vite, react-markdown for rendering
- **Storage:** JSON files in `data/conversations/`
- **Package Management:** uv for Python, npm for JavaScript
