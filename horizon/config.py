import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path = Path(os.getenv("HORIZON_DATA_DIR", "runtime"))
    backend: str = os.getenv("HORIZON_BACKEND", "replay")
    retrieval: str = os.getenv("HORIZON_RETRIEVAL", "lexical")
    ollama_url: str = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
    model: str = os.getenv("OLLAMA_MODEL", "qwen3:8b")
    embedding_model: str = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
    timeout: float = 120.0

    @property
    def database(self) -> Path:
        return self.data_dir / "warehouse.duckdb"
