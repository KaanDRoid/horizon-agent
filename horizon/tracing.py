import json
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from horizon.config import Settings


class Trace:
    def __init__(self, settings: Settings):
        self.id = uuid4().hex
        self.events = []
        self.started = perf_counter()
        self.settings = settings

    def add(self, kind: str, **data):
        self.events.append(
            {
                "kind": kind,
                "elapsed_ms": round((perf_counter() - self.started) * 1000, 2),
                "at": datetime.now(timezone.utc).isoformat(),
                **data,
            }
        )

    def save(self, response: dict):
        directory = self.settings.data_dir / "traces"
        directory.mkdir(parents=True, exist_ok=True)
        payload = {
            "trace_id": self.id,
            "backend": self.settings.backend,
            "model": self.settings.model if self.settings.backend == "ollama" else None,
            "retrieval": self.settings.retrieval,
            "events": self.events,
            "response": response,
        }
        (directory / f"{self.id}.json").write_text(
            json.dumps(payload, indent=2, default=str), encoding="utf-8"
        )
