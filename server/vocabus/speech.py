"""Chuyển giọng nói thành chữ (STT) và chữ thành giọng nói (TTS).

Mọi âm thanh trả về thiết bị đều là WAV: 16.000 mẫu/giây, 16 bit, 1 kênh.
"""

import base64
import io
import math
import struct
import wave

import httpx

from .config import Settings

SAMPLE_RATE = 16000


class SpeechError(RuntimeError):
    """Dịch vụ giọng nói bên ngoài gặp lỗi."""


def pcm_to_wav(pcm: bytes) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm)
    return buffer.getvalue()


def wav_to_pcm(data: bytes) -> bytes:
    """Lấy phần âm thanh, và báo lỗi nếu tệp không đúng định dạng của thiết bị."""
    try:
        with wave.open(io.BytesIO(data)) as w:
            if (w.getframerate(), w.getsampwidth(), w.getnchannels()) != (SAMPLE_RATE, 2, 1):
                raise ValueError("Cần WAV 16000 Hz, 16 bit, 1 kênh")
            return w.readframes(w.getnframes())
    except (wave.Error, EOFError) as e:
        raise ValueError(f"Không đọc được tệp WAV: {e}") from e


class MockSpeech:
    """Dùng để thử đường truyền và phần cứng khi chưa có khóa Google."""

    def __init__(self, transcript: str):
        self._transcript = transcript

    async def transcribe(self, audio: bytes, encoding: str, hints: list[str]) -> str:
        return self._transcript

    async def synthesize(self, text: str) -> bytes:

        samples = (
            int(8000 * math.sin(2 * math.pi * 440 * n / SAMPLE_RATE)) for n in range(SAMPLE_RATE)
        )
        return pcm_to_wav(b"".join(struct.pack("<h", s) for s in samples))


class GoogleSpeech:
    STT_URL = "https://speech.googleapis.com/v1/speech:recognize"
    TTS_URL = "https://texttospeech.googleapis.com/v1/text:synthesize"
    MAX_CACHE = 200

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self._settings = settings
        self._client = httpx.AsyncClient(
            timeout=8,
            headers={"X-Goog-Api-Key": settings.google_api_key},
            transport=transport,
        )
        self._cache: dict[str, bytes] = {}

    async def _post(self, url: str, body: dict) -> dict:
        try:
            response = await self._client.post(url, json=body)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            raise SpeechError(f"Google trả về lỗi {e.response.status_code}: {e.response.text[:300]}") from e
        except (httpx.HTTPError, ValueError) as e:
            raise SpeechError(f"Không gọi được Google: {type(e).__name__}") from e

    async def transcribe(self, audio: bytes, encoding: str, hints: list[str]) -> str:
        data = await self._post(
            self.STT_URL,
            {
                "config": {
                    "encoding": encoding,
                    "sampleRateHertz": SAMPLE_RATE,
                    "languageCode": "vi-VN",

                    "speechContexts": [{"phrases": hints[:500]}],
                },
                "audio": {"content": base64.b64encode(audio).decode()},
            },
        )

        return " ".join(
            r["alternatives"][0].get("transcript", "").strip()
            for r in data.get("results", [])
            if r.get("alternatives")
        ).strip()

    async def synthesize(self, text: str) -> bytes:
        if text not in self._cache:
            data = await self._post(
                self.TTS_URL,
                {
                    "input": {"text": text},
                    "voice": {
                        "languageCode": "vi-VN",
                        "name": self._settings.google_tts_voice,
                    },
                    "audioConfig": {
                        "audioEncoding": "LINEAR16",
                        "sampleRateHertz": SAMPLE_RATE,
                        "speakingRate": self._settings.tts_speaking_rate,
                    },
                },
            )
            try:

                wav = pcm_to_wav(wav_to_pcm(base64.b64decode(data["audioContent"])))
            except (KeyError, ValueError) as e:
                raise SpeechError(f"Âm thanh Google trả về không hợp lệ: {e}") from e
            if len(self._cache) >= self.MAX_CACHE:
                self._cache.pop(next(iter(self._cache)))
            self._cache[text] = wav
        return self._cache[text]


def make_speech(settings: Settings) -> MockSpeech | GoogleSpeech:
    if settings.speech_provider == "google":
        return GoogleSpeech(settings)
    return MockSpeech(settings.mock_transcript)
