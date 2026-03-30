"""
Configuration constants for the AI Website Builder.
Single source of truth for all tunable knobs.
"""
from __future__ import annotations

import sys

# ── LLM / Ollama ──────────────────────────────────────────────────────────────
OLLAMA_MODEL    = "ollama/qwen2.5-coder:7b"
OLLAMA_BASE_URL = "http://localhost:11434"

# ── Timeouts & Ports ──────────────────────────────────────────────────────────
AI_TIMEOUT           = 180      # seconds before we give up on crew.kickoff()
DEV_SERVER_BOOT_SECS = 2        # time to let http.server start
SERVER_PORT          = 8000
DASHBOARD_PORT       = 8001     # separate port for the dashboard

# ── Python executable ─────────────────────────────────────────────────────────
PYTHON_CMD = sys.executable

# ── Pipeline Stages ───────────────────────────────────────────────────────────
STAGES = ["CHECK", "PROJECT", "AI GENERATE", "WRITE FILES", "DEV SERVER"]
