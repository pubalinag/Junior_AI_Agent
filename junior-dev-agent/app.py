"""
AI HTML Website Builder — slim orchestrator.
All logic lives in focused modules; this file just wires the pipeline.
"""
from __future__ import annotations

import os
os.environ["PYTHONIOENCODING"] = "utf-8"

import sys
import time
import threading
import subprocess
import webbrowser
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from config import PYTHON_CMD, SERVER_PORT, DEV_SERVER_BOOT_SECS
from cli import (
    bold, green, grey, print_header, stage_banner, ok, info, warn, err,
    start_spinner, stop_spinner,
)
from utils import run_command, ensure_ollama_running, ask_user_for_task, slugify
from agent import build_agent, generate_site_files, write_generated_files
from dashboard import start_dashboard_server
import events


# ══════════════════════════════════════════════════════════════════════════════
#  PROJECT FOLDER
# ══════════════════════════════════════════════════════════════════════════════

def create_project_folder(project_root: Path) -> None:
    stage_banner("PROJECT", "Creating plain HTML / CSS / JS project folder")
    events.emit("stage_start", {"stage": "PROJECT", "index": 1})

    if project_root.exists():
        raise RuntimeError(
            f"Folder already exists: {project_root}\n"
            "  - Delete it first, or\n"
            "  - Use a different task description to get a new folder name."
        )
    project_root.mkdir(parents=True)
    ok(f"Created: {bold(str(project_root))}")
    events.emit("log", {"level": "success", "message": f"Created project folder: {project_root.name}"})
    events.emit("stage_complete", {"stage": "PROJECT", "index": 1})


# ══════════════════════════════════════════════════════════════════════════════
#  DEV SERVER
# ══════════════════════════════════════════════════════════════════════════════

def start_dev_server(project_root: Path) -> None:
    stage_banner("DEV SERVER", f"Launching Python http.server on port {SERVER_PORT}")
    events.emit("stage_start", {"stage": "DEV SERVER", "index": 4})

    url = f"http://localhost:{SERVER_PORT}"

    # Start the combined dashboard + site server
    start_dashboard_server(project_root, SERVER_PORT)

    start_spinner("Waiting for local server to start ...")
    time.sleep(DEV_SERVER_BOOT_SECS)
    stop_spinner(f"Server ready -> {bold(green(url))}")

    dashboard_url = f"{url}/dashboard"
    info(f"Dashboard  : {bold(green(dashboard_url))}")
    info("Opening dashboard in browser ...")

    events.emit("stage_complete", {"stage": "DEV SERVER", "index": 4})
    events.emit("server_ready", {"url": url, "dashboard": dashboard_url})

    # Open dashboard in browser instead of the raw site
    webbrowser.open(dashboard_url)

    print()
    print(bold("─" * 80))
    print(bold(green("  Your website is live!  Press Ctrl+C to stop the server.")))
    print(bold(f"  Site      : {url}"))
    print(bold(f"  Dashboard : {dashboard_url}"))
    print(bold("─" * 80))
    print(flush=True)

    # Keep the main thread alive
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print()
        info("Shutting down server ...")
        ok("Server stopped. Goodbye!")


# ══════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    print_header()

    try:
        # ── Stage CHECK ──────────────────────────────────────────────────
        stage_banner("CHECK", "Verifying system prerequisites")
        events.emit("stage_start", {"stage": "CHECK", "index": 0})

        py_ver = run_command([PYTHON_CMD, "--version"]).stdout.strip()
        ok(f"Python found  ({py_ver})")
        events.emit("log", {"level": "success", "message": f"Python found ({py_ver})"})

        ensure_ollama_running()
        events.emit("stage_complete", {"stage": "CHECK", "index": 0})

        # ── Get task ─────────────────────────────────────────────────────
        user_task = ask_user_for_task()
        if not user_task:
            raise RuntimeError("No task was provided.")

        project_slug = slugify(user_task)
        project_root = Path.cwd() / project_slug

        print()
        info(f"Task    : {bold(user_task)}")
        info(f"Folder  : {bold(str(project_root))}")
        events.emit("log", {"level": "info", "message": f"Task: {user_task}"})
        events.emit("log", {"level": "info", "message": f"Folder: {project_root.name}"})

        # ── Pipeline ─────────────────────────────────────────────────────
        create_project_folder(project_root)

        agent     = build_agent()
        generated = generate_site_files(agent, user_task, project_root.name, project_root)

        write_generated_files(project_root, generated)
        start_dev_server(project_root)

    except KeyboardInterrupt:
        print()
        warn("Interrupted by user.")
        sys.exit(0)
    except Exception as exc:
        print()
        err(str(exc))
        events.emit("error", {"message": str(exc)})
        sys.exit(1)


if __name__ == "__main__":
    main()