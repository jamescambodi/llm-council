"""Configuration for the LLM Council.

Council models are served by NVIDIA Build/NIM (OpenAI-compatible endpoint).
The chairman step supports two modes, controlled by CHAIRMAN_MODE:

  "manual"  — no API call; exports a Markdown packet for pasting into Claude
              Desktop (or any other LLM). Default.
  "api"     — calls CHAIRMAN_MODEL via the appropriate provider (OpenAI or
              NVIDIA, resolved by providers.py).

No API keys are hardcoded; all secrets come from environment variables.
"""

import os
from dotenv import load_dotenv

load_dotenv()

# ── NVIDIA Build / NIM (council models) ──────────────────────────────────────
# Required: API key from https://build.nvidia.com/
NVIDIA_API_KEY = os.getenv("NVIDIA_API_KEY")
NVIDIA_BASE_URL = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1")

# ── OpenAI (optional, only needed when CHAIRMAN_MODE="api" + an OpenAI model) ─
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")

# ── Legacy OpenRouter fallback (not used by default flow) ────────────────────
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"

# ── Council models (queried in parallel via NVIDIA NIM) ──────────────────────
COUNCIL_MODELS = [
    "nvidia/nemotron-3-super-120b-a12b",   # replaces ultra-550b (timed out on free tier)
    "deepseek-ai/deepseek-v4-pro",
    "moonshotai/kimi-k2.6",
    "z-ai/glm-5.1",
    "mistralai/mistral-medium-3.5-128b",
]

# ── Chairman configuration ───────────────────────────────────────────────────
# "manual": export a Markdown packet; no API call made.
# "api"   : call CHAIRMAN_MODEL via providers.py.
CHAIRMAN_MODE = os.getenv("CHAIRMAN_MODE", "manual")

# Display label shown in the UI / packet when mode is "manual".
CHAIRMAN_MODEL_LABEL = os.getenv("CHAIRMAN_MODEL_LABEL", "Claude Opus 4.8 Desktop")

# Model called when CHAIRMAN_MODE="api". Leave blank to disable API chairman.
CHAIRMAN_MODEL = os.getenv("CHAIRMAN_MODEL", "")

# ── Title generation (uses a fast NVIDIA council model) ──────────────────────
# Default: Mistral Medium (small, fast). Must be a NVIDIA-routed model.
TITLE_MODEL = os.getenv("TITLE_MODEL", "mistralai/mistral-medium-3.5-128b")

# ── Provider routing ─────────────────────────────────────────────────────────
# Comma-separated list of model IDs that should route to OpenAI instead of NVIDIA.
# Empty by default — only needed for CHAIRMAN_MODE="api" with an OpenAI model.
_openai_models_env = os.getenv("OPENAI_MODELS", "")
OPENAI_MODELS: set = set(filter(None, _openai_models_env.split(",")))

# ── Storage ──────────────────────────────────────────────────────────────────
DATA_DIR = "data/conversations"
CHAIRMAN_PACKET_DIR = os.getenv("CHAIRMAN_PACKET_DIR", "data/chairman_packets")
