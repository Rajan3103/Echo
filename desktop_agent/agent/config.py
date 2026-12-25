"""Settings from desktop_agent/.env. Real environment variables take precedence."""
import os
from pathlib import Path
from typing import Literal, Mapping, Optional

from dotenv import dotenv_values
from pydantic import BaseModel, Field, SecretStr, ValidationError, field_validator, model_validator

from .errors import AgentError

DEFAULT_PATH = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseModel):
    ai_provider: Literal["ollama", "openai", "none"] = "ollama"
    ollama_url: str = Field("http://localhost:11434", pattern=r"^https?://")
    ollama_model: str = "qwen2.5:3b"
    ollama_context_tokens: int = Field(12_288, ge=4096)
    # Only for models that can think; leave empty for the others
    ollama_think: Optional[bool] = None
    openai_api_key: Optional[SecretStr] = None
    openai_model: str = "gpt-6-luna"
    max_steps: int = Field(8, ge=1, le=30)
    model_timeout_seconds: float = Field(120, gt=0)
    request_timeout_seconds: float = Field(240, gt=0)
    tool_timeout_seconds: float = Field(30, gt=0)
    dry_run: bool = False
    speak_confirmations: bool = False
    # Tool names, separated by commas
    ask_first_tools: frozenset[str] = frozenset()
    blocked_tools: frozenset[str] = frozenset()
    emergency_stop_hotkey: str = "ctrl+alt+x"
    # Voice
    wake_word: str = "hey_jarvis"
    wake_threshold: float = Field(0.5, gt=0, lt=1)
    push_to_talk_hotkey: str = "ctrl+alt+v"
    audio_input: Optional[str] = None
    audio_output: Optional[str] = None
    whisper_model: str = "base.en"
    whisper_language: str = "en"
    whisper_device: Literal["cpu", "cuda"] = "cpu"
    tts_engine: Literal["piper", "windows"] = "piper"
    piper_voice: str = "en_GB-alan-medium"
    windows_voice: Optional[str] = None
    silence_seconds: float = Field(0.8, ge=0.3, le=5)
    follow_up_seconds: float = Field(6, ge=0, le=30)
    voice_volume: float = Field(0.7, gt=0, le=1)
    voice_chime: bool = True
    history_turns: int = Field(8, ge=0, le=50)

    @field_validator("ask_first_tools", "blocked_tools", mode="before")
    @classmethod
    def _split(cls, value):
        return [part.strip() for part in value.split(",") if part.strip()] if isinstance(value, str) else value

    @field_validator("ai_provider", mode="before")
    @classmethod
    def _lowercase(cls, value):
        return value.lower() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _openai_needs_a_key(self):
        if self.ai_provider == "openai" and self.openai_api_key is None:
            raise ValueError("AI_PROVIDER=openai needs OPENAI_API_KEY")
        return self

    @classmethod
    def load(cls, path: Path = DEFAULT_PATH, environ: Mapping[str, str] = os.environ) -> "Settings":
        values = {**dotenv_values(path), **environ}
        fields = {name: value.strip() for name in cls.model_fields
                  if (value := values.get(name.upper())) and value.strip()}
        try:
            return cls(**fields)
        except ValidationError as e:
            # Built by hand: the default text would print the API key
            problems = "; ".join(f"{'.'.join(map(str, p['loc'])).upper()} {p['msg']}".strip() for p in e.errors())
            raise AgentError(f"Invalid settings: {problems}") from None
