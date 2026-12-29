import base64
import dataclasses
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from vocabus.app import MAX_AUDIO_BYTES, create_app
from vocabus.config import SERVER_DIR, Settings, load_settings
from vocabus.speech import GoogleSpeech, MockSpeech, pcm_to_wav, wav_to_pcm

SETTINGS = Settings(
    speech_provider="mock",
    mock_transcript="cho bà hỏi đi bến xe Giáp Bát",
    google_api_key="k",
    google_tts_voice="vi-VN-Standard-A",
    tts_speaking_rate=0.9,
    device_token="bi-mat",
    routes_file=SERVER_DIR / "data/routes.sample.json",
    stop_routes=(),
    luggage_reminder=True,
)
HEADERS = {"X-Device-Token": "bi-mat", "Content-Type": "audio/x-mulaw"}


def make_client(transcript=SETTINGS.mock_transcript):
    return TestClient(create_app(SETTINGS, MockSpeech(transcript)))


def test_health_needs_no_token():
    assert make_client().get("/health").json() == {"status": "ok"}


def test_ask_returns_device_ready_wav():
    r = make_client().post("/ask", content=b"\xff" * 16000, headers=HEADERS)
    assert r.status_code == 200
    assert (r.headers["x-status"], r.headers["x-routes"]) == ("found", "29")

    assert r.content[36:40] == b"data" and int(r.headers["content-length"]) == len(r.content)
    assert len(wav_to_pcm(r.content)) == len(r.content) - 44


def test_empty_transcript_asks_to_repeat():
    r = make_client("").post("/ask", content=b"\xff" * 100, headers=HEADERS)
    assert r.headers["x-status"] == "not_understood"


@pytest.mark.parametrize(
    "headers, body, code",
    [
        ({**HEADERS, "X-Device-Token": "sai"}, b"x", 401),
        ({**HEADERS, "Content-Type": "text/plain"}, b"x", 415),
        ({**HEADERS, "Content-Type": "audio/wav"}, b"khong phai wav", 400),
        (HEADERS, b"x" * (MAX_AUDIO_BYTES + 1), 413),
    ],
)
def test_bad_requests(headers, body, code):
    assert make_client().post("/ask", content=body, headers=headers).status_code == code


def test_blank_lines_in_env_use_defaults(monkeypatch):
    for name in ("SPEECH_PROVIDER", "ROUTES_FILE", "LUGGAGE_REMINDER"):
        monkeypatch.setenv(name, "")
    monkeypatch.setenv("TTS_SPEAKING_RATE", "0,8")
    settings = load_settings()
    assert settings.speech_provider == "mock"
    assert settings.routes_file.is_file()
    assert settings.luggage_reminder
    assert settings.tts_speaking_rate == 0.8


def test_unknown_stop_route_is_reported():
    with pytest.raises(ValueError, match="999"):
        create_app(dataclasses.replace(SETTINGS, stop_routes=("29", "999")), MockSpeech(""))


def google_client(handler):
    speech = GoogleSpeech(SETTINGS, transport=httpx.MockTransport(handler))
    return TestClient(create_app(SETTINGS, speech))


def test_google_requests():
    """Giả lập Google để kiểm tra nội dung gửi đi; không gọi dịch vụ thật."""
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append((request.url.host, body))
        assert request.headers["x-goog-api-key"] == "k"
        if request.url.host == "speech.googleapis.com":
            return httpx.Response(
                200, json={"results": [{"alternatives": [{"transcript": "đi viện Mắt"}]}]}
            )
        return httpx.Response(
            200, json={"audioContent": base64.b64encode(pcm_to_wav(b"\0\0" * 10)).decode()}
        )

    client = google_client(handler)
    for _ in range(2):
        r = client.post("/ask", content=b"\xff" * 100, headers=HEADERS)
        assert r.headers["x-routes"] == "38"
    assert calls[0][1]["config"]["encoding"] == "MULAW"
    assert "38" in calls[1][1]["input"]["text"]
    assert len(calls) == 3


def test_google_failure_becomes_502():
    client = google_client(lambda request: httpx.Response(403, text="bị từ chối"))
    assert client.post("/ask", content=b"\xff", headers=HEADERS).status_code == 502
