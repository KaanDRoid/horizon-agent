"""Loopback-only demo API. Role selection is a workflow hint, not authentication."""

import json
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from horizon.config import Settings
from horizon.graph import AgentService, Question


class Feedback(BaseModel):
    helpful: bool
    comment: str = Field(default="", max_length=2000)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="Horizon Agent · Synthetic Portfolio Demo", version="0.1.0")
    service = AgentService(settings)
    gate = Lock()

    @app.get("/", response_class=HTMLResponse)
    def home():
        return Path(__file__).with_name("viewer.html").read_text(encoding="utf-8")

    @app.get("/health")
    def health():
        return {
            "status": "ready" if settings.database.exists() else "data_missing",
            "backend": settings.backend,
            "retrieval": settings.retrieval,
            "model": settings.model if settings.backend == "ollama" else None,
            "synthetic": True,
            "model_readiness": "not checked; use CLI doctor",
        }

    @app.get("/assets")
    def assets():
        return service.tools.portfolio()

    @app.post("/ask")
    def ask(question: Question):
        if not settings.database.exists():
            raise HTTPException(503, "Run python -m horizon seed first")
        if not gate.acquire(blocking=False):
            raise HTTPException(429, "One request is already running; retry after it completes")
        try:
            return service.run(question)
        finally:
            gate.release()

    def trace_path(trace_id: str):
        import re

        if not re.fullmatch(r"[0-9a-f]{32}", trace_id):
            raise HTTPException(404, "Trace not found")
        path = settings.data_dir / "traces" / f"{trace_id}.json"
        if not path.exists():
            raise HTTPException(404, "Trace not found")
        return path

    @app.get("/traces")
    def traces():
        files = sorted(
            (settings.data_dir / "traces").glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True
        )[:30]
        return [{"trace_id": p.stem} for p in files]

    @app.get("/traces/{trace_id}")
    def trace_detail(trace_id: str):
        return json.loads(trace_path(trace_id).read_text(encoding="utf-8"))

    @app.post("/traces/{trace_id}/feedback")
    def feedback(trace_id: str, body: Feedback):
        trace_path(trace_id)
        # Unique files avoid append races without editing the original audit trace.
        from uuid import uuid4

        directory = settings.data_dir / "feedback"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"{uuid4().hex}.json").write_text(
            json.dumps({"trace_id": trace_id, **body.model_dump()}), encoding="utf-8"
        )
        return {"saved": True}

    return app


app = create_app()
