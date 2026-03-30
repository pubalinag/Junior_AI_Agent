"""
Lightweight thread-safe event bus for pipeline → dashboard communication.
Pipeline stages emit events; the dashboard SSE endpoint reads them.
"""
from __future__ import annotations

import json
import queue
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class Event:
    """A single pipeline event."""
    event_type: str          # stage_start, stage_complete, log, file_written, server_ready, error
    data: dict[str, Any]     # payload
    timestamp: float = field(default_factory=time.time)

    def to_sse(self) -> str:
        """Format as a Server-Sent Event string."""
        payload = json.dumps({"type": self.event_type, "data": self.data, "ts": self.timestamp})
        return f"event: message\ndata: {payload}\n\n"


class EventBus:
    """Thread-safe event bus with fan-out to multiple SSE subscribers."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: list[queue.Queue[Event]] = []
        self._history: list[Event] = []          # replayed to new subscribers

    def emit(self, event_type: str, data: Optional[dict[str, Any]] = None) -> None:
        """Publish an event to all current subscribers."""
        evt = Event(event_type=event_type, data=data or {})
        with self._lock:
            self._history.append(evt)
            for q in self._subscribers:
                q.put_nowait(evt)

    def subscribe(self) -> queue.Queue[Event]:
        """Register a new subscriber; replays full history first."""
        q: queue.Queue[Event] = queue.Queue()
        with self._lock:
            for evt in self._history:
                q.put_nowait(evt)
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue[Event]) -> None:
        with self._lock:
            try:
                self._subscribers.remove(q)
            except ValueError:
                pass


# ── Global singleton ──────────────────────────────────────────────────────────
bus = EventBus()


def emit(event_type: str, data: Optional[dict[str, Any]] = None) -> None:
    """Convenience: emit via the global bus."""
    bus.emit(event_type, data)
