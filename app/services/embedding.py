"""Local BGE embedding adapter; model weights never leave the configured path."""

import logging
from collections.abc import Callable
from pathlib import Path
from threading import RLock
from time import perf_counter
from typing import Any, Protocol

from app.core.exceptions import MatchCalculationError
from app.core.logging import log_event
from app.services.memo import Memo, digest

DEFAULT_EMBEDDING_MODEL_PATH = Path("E:/00project/02agent/models/bge-large-zh-v1.5")


class EmbeddingClient(Protocol):
    model_id: str

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...


class BGEEmbeddingClient:
    """Lazily load bge-large-zh-v1.5 from local storage."""

    model_id = "bge-large-zh-v1.5"

    def __init__(
        self,
        model_path: Path | str = DEFAULT_EMBEDDING_MODEL_PATH,
        *,
        device: str = "cpu",
        loader: Callable[[Path, str], Any] | None = None,
    ) -> None:
        self.model_path = Path(model_path)
        self.device = device
        self._loader = loader or _load_sentence_transformer
        self._model: Any | None = None
        self._lock = RLock()
        self._vectors = Memo("embedding", 1024)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        keys = [digest(t) for t in texts]
        unique = dict(zip(keys, texts, strict=True))
        with self._lock:
            vectors = {key: self._vectors.get(key) for key in unique}
            missing = [key for key in unique if vectors[key] is None]
            if missing:
                encoded = self._encode([unique[key] for key in missing])
                if len(encoded) != len(missing):
                    raise MatchCalculationError("Embedding vector count mismatch.")
                for key, vector in zip(missing, encoded, strict=True):
                    vectors[key] = vector
                    self._vectors.put(key, vector)
            return [list(vectors[key]) for key in keys]

    def _encode(self, texts):
        model = self._get_model()
        try:
            encoded = model.encode(
                texts,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
            values = encoded.tolist() if hasattr(encoded, "tolist") else encoded
            return [[float(value) for value in vector] for vector in values]
        except Exception:
            raise MatchCalculationError(
                "Local embedding inference failed for bge-large-zh-v1.5."
            ) from None

    def _get_model(self) -> Any:
        with self._lock:
            return self._load_model()

    def _load_model(self) -> Any:
        if self._model is not None:
            return self._model
        if not self.model_path.is_dir():
            raise MatchCalculationError(
                "Local embedding model directory does not exist: " + str(self.model_path)
            )
        started = perf_counter()
        log_event(
            logging.getLogger("jobpilot"),
            "embedding.load.started",
            node="embedding",
            status="running",
            model=self.model_id,
        )
        try:
            self._model = self._loader(self.model_path, self.device)
        except Exception:
            raise MatchCalculationError(
                "Local embedding model could not be loaded: bge-large-zh-v1.5."
            ) from None
        log_event(
            logging.getLogger("jobpilot"),
            "embedding.load.completed",
            node="embedding",
            status="success",
            duration_ms=round((perf_counter() - started) * 1000, 2),
            model=self.model_id,
        )
        return self._model


def _load_sentence_transformer(model_path: Path, device: str) -> Any:
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(
        str(model_path),
        device=device,
        local_files_only=True,
    )
