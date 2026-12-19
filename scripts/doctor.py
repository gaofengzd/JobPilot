"""Read-only readiness checks; never print API keys or call a provider."""

import argparse
import importlib.util
import json
import socket
from pathlib import Path

from app.core.config import load_settings


def check(port=8000):
    settings = load_settings()
    results = []

    def record(name, ok, hint):
        results.append({"check": name, "ok": bool(ok), "hint": hint})

    record(
        "llm_config",
        settings.llm_model.strip() and settings.llm_api_key.get_secret_value().strip(),
        "Set LLM_MODEL, LLM_API_KEY and LLM_BASE_URL in project .env",
    )
    record(
        "model_endpoint",
        settings.llm_base_url is not None,
        "Set the explicit GLM OpenAI-compatible endpoint",
    )
    record(
        "embedding_weights",
        (settings.embedding_model_path / "config.json").is_file(),
        "Set EMBEDDING_MODEL_PATH to local bge-large-zh-v1.5 weights",
    )
    record(
        "knowledge",
        settings.knowledge_dir.is_dir() and any(settings.knowledge_dir.glob("*.md")),
        "Provide Markdown knowledge materials",
    )
    record(
        "web_build",
        Path("frontend/dist/index.html").is_file(),
        "Run npm ci and npm run build in frontend",
    )
    record(
        "python_runtime",
        all(
            importlib.util.find_spec(x) is not None
            for x in ["fastapi", "langgraph", "sentence_transformers", "faiss"]
        ),
        "Run uv sync --locked",
    )
    try:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", port))
        available = True
    except OSError:
        available = False
    record(
        "port", available, f"Port {port} must be free before starting; choose another with --port"
    )
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    try:
        results = check(args.port)
    except Exception as exc:
        print(json.dumps({"ready": False, "error_type": type(exc).__name__}))
        return 1
    ready = all(x["ok"] for x in results)
    print(json.dumps({"ready": ready, "checks": results}, ensure_ascii=False, indent=2))
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
