"""
Terminal display utilities — colors, spinners, banners and status helpers.
"""
from __future__ import annotations

import sys
import threading
import time
from typing import Optional

from config import STAGES

# ══════════════════════════════════════════════════════════════════════════════
#  ANSI COLOUR HELPERS
# ══════════════════════════════════════════════════════════════════════════════

_ANSI = sys.stdout.isatty()


def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _ANSI else text


def bold(t: str)   -> str: return _c("1",    t)
def green(t: str)  -> str: return _c("1;32", t)
def yellow(t: str) -> str: return _c("1;33", t)
def cyan(t: str)   -> str: return _c("1;36", t)
def red(t: str)    -> str: return _c("1;31", t)
def grey(t: str)   -> str: return _c("2",    t)
def blue(t: str)   -> str: return _c("1;34", t)


# ══════════════════════════════════════════════════════════════════════════════
#  STATUS PRINTERS
# ══════════════════════════════════════════════════════════════════════════════

def ok(msg: str)   -> None: print(f"  {green('✔')}  {msg}", flush=True)
def info(msg: str) -> None: print(f"  {blue('ℹ')}  {msg}", flush=True)
def warn(msg: str) -> None: print(f"  {yellow('⚠')}  {msg}", flush=True)
def err(msg: str)  -> None: print(f"  {red('✘')}  {red(msg)}", flush=True)


def print_header() -> None:
    width = 80
    print()
    print(bold("─" * width))
    print(bold("  🤖  AI HTML Website Builder"))
    print(bold("─" * width))
    print(f"  {'  →  '.join(grey(s) for s in STAGES)}")
    print(bold("─" * width))
    print(flush=True)


def stage_banner(stage: str, description: str) -> None:
    idx   = STAGES.index(stage) + 1 if stage in STAGES else "?"
    total = len(STAGES)
    print(f"\n{cyan(f'[{idx}/{total}]')} {bold(cyan(stage))}  {grey(description)}", flush=True)
    print(cyan("  " + "─" * 64), flush=True)


# ══════════════════════════════════════════════════════════════════════════════
#  SPINNER
# ══════════════════════════════════════════════════════════════════════════════

SPINNER_FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

_spinner_active                          = False
_spinner_thread: Optional[threading.Thread] = None
_spinner_stop                            = threading.Event()


def start_spinner(label: str) -> None:
    """Show an animated braille spinner on TTY; a plain line on non-TTY."""
    global _spinner_active, _spinner_thread
    if not _ANSI:
        print(f"  …  {label}", flush=True)
        return
    _spinner_stop.clear()
    _spinner_active = True

    def _spin() -> None:
        i = 0
        while not _spinner_stop.is_set():
            frame = yellow(SPINNER_FRAMES[i % len(SPINNER_FRAMES)])
            sys.stdout.write(f"\r  {frame}  {label}   ")
            sys.stdout.flush()
            time.sleep(0.08)
            i += 1
        sys.stdout.write("\r" + " " * (len(label) + 12) + "\r")
        sys.stdout.flush()

    _spinner_thread = threading.Thread(target=_spin, daemon=True)
    _spinner_thread.start()


def stop_spinner(success_label: str = "") -> None:
    """Stop the spinner; print success_label as ✔ if provided."""
    global _spinner_active
    if _spinner_active:
        _spinner_stop.set()
        if _spinner_thread:
            _spinner_thread.join(timeout=1)
        _spinner_active = False
    if success_label:
        ok(success_label)
