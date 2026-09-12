"""Record local verification inputs without credentials or personal environment variables."""

import hashlib
import json
import platform
from importlib.metadata import version
from pathlib import Path

import httpx

root = Path(__file__).resolve().parents[1]
inputs = sorted((root / "horizon").glob("*.py")) + [root / "eval/cases.json", root / "uv.lock"]
hashes = {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
payload = {
    "python": platform.python_version(),
    "platform": platform.system(),
    "dependencies": {
        name: version(name) for name in ["duckdb", "langgraph", "chromadb", "fastapi", "pytest"]
    },
    "sha256": hashes,
    "dataset": json.loads((root / "runtime/manifest.json").read_text()),
    "ollama_version": httpx.get("http://127.0.0.1:11434/api/version", timeout=5).json(),
    "models": httpx.get("http://127.0.0.1:11434/api/tags", timeout=5).json(),
}
(root / "eval/results/provenance.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
print("Recorded dependency versions, model digests, dataset manifest and source hashes.")
