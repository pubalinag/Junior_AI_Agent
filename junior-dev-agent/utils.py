"""
General-purpose utilities — subprocess helpers, slug generation,
Ollama health checks, and user input.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

from config import OLLAMA_BASE_URL, OLLAMA_MODEL, PYTHON_CMD
from cli import bold, grey, yellow, red, ok, info, err
import events


# ══════════════════════════════════════════════════════════════════════════════
#  SUBPROCESS HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def stream_subprocess(
    cmd: list[str],
    cwd: Optional[Path] = None,
    env: Optional[dict] = None,
    prefix: str = "  │  ",
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run a subprocess and stream every output line live, colour-coded."""
    merged_env = {**os.environ, **(env or {})}
    merged_env["PYTHONIOENCODING"] = "utf-8"

    process = subprocess.Popen(
        cmd,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        shell=False,
        env=merged_env,
    )

    lines: list[str] = []
    assert process.stdout is not None
    for raw_line in process.stdout:
        line = raw_line.rstrip("\n")
        lines.append(line)
        if not line.strip():
            continue
        lower = line.lower()
        if "error" in lower or "err!" in lower:
            print(f"{prefix}{red(line)}", flush=True)
            events.emit("log", {"level": "error", "message": line})
        elif "warn" in lower:
            print(f"{prefix}{yellow(line)}", flush=True)
            events.emit("log", {"level": "warn", "message": line})
        else:
            print(f"{prefix}{grey(line)}", flush=True)
            events.emit("log", {"level": "info", "message": line})

    process.wait()
    if check and process.returncode != 0:
        raise RuntimeError(
            f"Command failed (exit {process.returncode}): {' '.join(cmd)}"
        )
    return subprocess.CompletedProcess(
        args=cmd, returncode=process.returncode,
        stdout="\n".join(lines), stderr="",
    )


def run_command(
    cmd: list[str],
    cwd: Optional[Path] = None,
    check: bool = True,
    env: Optional[dict] = None,
) -> subprocess.CompletedProcess[str]:
    """Silent run — used for quick version checks."""
    merged_env = {**os.environ, **(env or {})}
    merged_env["PYTHONIOENCODING"] = "utf-8"
    result = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        shell=False,
        env=merged_env,
    )
    if check and result.returncode != 0:
        stderr = (result.stderr or "").strip()
        stdout = (result.stdout or "").strip()
        raise RuntimeError(
            f"Command failed (exit {result.returncode}): {' '.join(cmd)}\n"
            f"{stderr or stdout}"
        )
    return result


# ══════════════════════════════════════════════════════════════════════════════
#  SLUG & TOOL CHECKS
# ══════════════════════════════════════════════════════════════════════════════

def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    if len(text) > 60:
        text = text[:60].rsplit("-", 1)[0]
    return text or "ai-generated-site"


def ensure_tool_exists(tool: str) -> None:
    """Raise a clear error if a CLI tool isn't on PATH."""
    if shutil.which(tool) is None:
        raise RuntimeError(
            f"'{tool}' was not found in PATH.\n"
            f"  Install it and restart your terminal."
        )


def ensure_ollama_running() -> None:
    """Ping the Ollama API; give an actionable error if it's not reachable."""
    info("Checking Ollama server ...")
    events.emit("log", {"level": "info", "message": "Checking Ollama server..."})
    try:
        with urllib.request.urlopen(
            f"{OLLAMA_BASE_URL}/api/tags", timeout=5
        ) as resp:
            if resp.status != 200:
                raise RuntimeError(f"Ollama returned HTTP {resp.status}")
    except (urllib.error.URLError, OSError) as exc:
        raise RuntimeError(
            f"Cannot reach Ollama at {OLLAMA_BASE_URL}.\n"
            "  - Install Ollama : https://ollama.com\n"
            f"  - Pull the model : ollama pull {OLLAMA_MODEL.split('/')[-1]}\n"
            "  - Start it       : ollama serve"
        ) from exc
    ok(f"Ollama reachable at {OLLAMA_BASE_URL}")
    events.emit("log", {"level": "success", "message": f"Ollama reachable at {OLLAMA_BASE_URL}"})


# ══════════════════════════════════════════════════════════════════════════════
#  USER INPUT
# ══════════════════════════════════════════════════════════════════════════════

def ask_user_for_task() -> str:
    from cli import cyan
    if len(sys.argv) > 1:
        return " ".join(sys.argv[1:]).strip()
    print(bold("\nDescribe the website you want to build:"))
    print(grey(
        "  Example: A modern responsive landing page for a SaaS product\n"
        "           with navbar, hero, features, pricing, FAQ, and footer"
    ))
    return input(f"\n  {cyan('Task')} -> ").strip()


def save_debug_output(project_root: Path, text: str) -> None:
    """Always write the raw AI output so users can inspect it if parsing fails."""
    try:
        (project_root / "ai_raw_output.txt").write_text(text, encoding="utf-8")
    except OSError:
        pass  # non-fatal
