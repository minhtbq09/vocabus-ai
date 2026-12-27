"""Đọc cài đặt từ biến môi trường (hoặc từ tệp .env)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

SERVER_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    speech_provider: str
    mock_transcript: str
    google_api_key: str
    google_tts_voice: str
    tts_speaking_rate: float
    device_token: str
    routes_file: Path
    stop_routes: tuple[str, ...]
    luggage_reminder: bool


def load_settings() -> Settings:
    load_dotenv(SERVER_DIR / ".env")
    env = os.environ.get

    settings = Settings(
        speech_provider=env("SPEECH_PROVIDER", "mock").strip().lower(),
        mock_transcript=env("MOCK_TRANSCRIPT", ""),
        google_api_key=env("GOOGLE_API_KEY", "").strip(),
        google_tts_voice=env("GOOGLE_TTS_VOICE", "vi-VN-Standard-A").strip(),
        tts_speaking_rate=float(env("TTS_SPEAKING_RATE", "0.9")),
        device_token=env("DEVICE_TOKEN", "").strip(),

        routes_file=SERVER_DIR / env("ROUTES_FILE", "data/routes.sample.json"),
        stop_routes=tuple(
            r.strip().upper() for r in env("STOP_ROUTES", "").split(",") if r.strip()
        ),
        luggage_reminder=env("LUGGAGE_REMINDER", "1").strip() == "1",
    )

    if settings.speech_provider not in ("mock", "google"):
        raise ValueError("SPEECH_PROVIDER phải là 'mock' hoặc 'google'")
    if settings.speech_provider == "google":
        if not settings.google_api_key:
            raise ValueError("SPEECH_PROVIDER=google cần có GOOGLE_API_KEY trong .env")

        if not settings.device_token:
            raise ValueError("SPEECH_PROVIDER=google cần có DEVICE_TOKEN trong .env")
    return settings
