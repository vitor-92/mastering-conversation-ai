"""Runtime configuration, from environment variables (prefix ``CONVERSA_``) or ``.env``."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

from conversa.adapters.llm_openai import StructuredOutputMode

REPO_ROOT = Path(__file__).resolve().parents[3]


class LLMProvider(StrEnum):
    OPENAI_COMPATIBLE = "openai_compatible"
    CLAUDE_CODE = "claude_code"  # local Claude Code login (subscription); see ADR 0009
    DEMO = "demo"


class Settings(BaseSettings):
    # The repo-root .env (shared with Docker Compose) is read first; a .env in the
    # working directory overrides it.
    model_config = SettingsConfigDict(
        env_prefix="CONVERSA_", env_file=(REPO_ROOT / ".env", ".env"), extra="ignore"
    )

    # --- model backend ---
    llm_provider: LLMProvider = LLMProvider.OPENAI_COMPATIBLE
    llm_base_url: str = "http://localhost:11434/v1"  # Ollama default
    llm_model: str = "gemma3:4b"
    llm_api_key: str = "local"
    llm_timeout_s: float = 120.0
    llm_structured_output: StructuredOutputMode = StructuredOutputMode.JSON_SCHEMA
    # claude_code provider: model alias ("sonnet", "haiku", "opus") or full model id.
    claude_model: str = "opus"
    claude_effort: str | None = None  # low | medium | high; None = model default
    # Per-agent model routing: e.g. a bigger model for corrections, a faster one for chat.
    corrector_model: str | None = None
    summarizer_model: str | None = None

    # --- conversation ---
    history_window: int = 12
    corrector_few_shot: bool = True

    # --- voice (speech-to-text + text-to-speech, in-process; ADR 0010) ---
    speech_enabled: bool = True
    speech_preload: bool = True  # download/load models in the background at startup
    stt_model: str = "small.en"  # faster-whisper: base.en is faster, "small" is multilingual
    stt_device: str = "cpu"  # "cuda" needs CUDA 12 + cuDNN 9 libraries
    stt_compute_type: str = "int8"
    tts_voice: str = "af_heart"  # Kokoro voice id; see GET /api/speech
    tts_model_file: str = "kokoro-v1.0.int8.onnx"  # or kokoro-v1.0.onnx (fp32, 310 MB)
    models_dir: Path = REPO_ROOT / "data" / "models"

    # --- storage & content ---
    database_path: Path = REPO_ROOT / "data" / "conversa.db"
    content_dir: Path = REPO_ROOT / "content"
    target_language: str = "en"
    native_language: str = "pt-BR"

    # --- web ---
    frontend_dist: Path = REPO_ROOT / "frontend" / "dist"
    cors_origins: list[str] = ["http://localhost:5173"]
    host: str = "127.0.0.1"
    port: int = 8000

    @property
    def content_root(self) -> Path:
        return self.content_dir / self.target_language / self.native_language
