"""Máy chủ VocaBus AI.

Chạy trong thư mục server/:
    uvicorn vocabus.app:create_app --factory --host 0.0.0.0 --port 8000
"""

import logging
import secrets

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .config import Settings, load_settings
from .reply import Reply, answer
from .routes import RouteDatabase
from .speech import SpeechError, make_speech, wav_to_pcm

log = logging.getLogger("uvicorn.error")


MAX_AUDIO_BYTES = 512 * 1024


class Question(BaseModel):
    text: str = Field(max_length=500, examples=["Cho bà hỏi đi bến xe Giáp Bát thì đi xe nào"])


async def read_limited(request: Request) -> bytes:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_AUDIO_BYTES:
            raise HTTPException(413, "Đoạn ghi âm quá dài")
    return bytes(body)


def create_app(settings: Settings | None = None, speech=None) -> FastAPI:
    settings = settings or load_settings()
    speech = speech or make_speech(settings)
    db = RouteDatabase.load(settings.routes_file)
    unknown = set(settings.stop_routes) - {r.number for r in db.routes}
    if unknown:
        raise ValueError(f"STOP_ROUTES có tuyến không nằm trong dữ liệu: {', '.join(sorted(unknown))}")
    hints = [p.name for p in db.places.values()]

    app = FastAPI(title="VocaBus AI")

    def check_token(x_device_token: str = Header(default="")) -> None:
        if settings.device_token and not secrets.compare_digest(
            x_device_token.encode(), settings.device_token.encode()
        ):
            raise HTTPException(401, "Sai DEVICE_TOKEN")

    def make_reply(transcript: str) -> Reply:
        return answer(transcript, db, settings.stop_routes, settings.luggage_reminder)

    @app.get("/health")
    def health() -> dict:
        """Thiết bị gọi địa chỉ này sau khi thức dậy để kiểm tra mạng."""
        return {"status": "ok"}

    @app.post("/ask-text", dependencies=[Depends(check_token)])
    def ask_text(question: Question) -> Reply:
        """Thử phần tìm tuyến bằng chữ, không cần micro."""
        return make_reply(question.text)

    @app.post("/ask", dependencies=[Depends(check_token)])
    async def ask(request: Request) -> Response:
        """Nhận âm thanh, trả về câu trả lời dạng WAV."""
        audio = await read_limited(request)
        content_type = request.headers.get("content-type", "").split(";")[0].strip()
        if content_type == "audio/x-mulaw":
            encoding = "MULAW"
        elif content_type in ("audio/wav", "audio/x-wav"):
            encoding = "LINEAR16"
            try:
                audio = wav_to_pcm(audio)
            except ValueError as e:
                raise HTTPException(400, str(e)) from e
        else:
            raise HTTPException(415, "Content-Type phải là audio/x-mulaw hoặc audio/wav")

        try:
            transcript = await speech.transcribe(audio, encoding, hints) if audio else ""
            reply = make_reply(transcript)
            wav = await speech.synthesize(reply.text)
        except SpeechError as e:
            log.error("%s", e)
            raise HTTPException(502, "Dịch vụ giọng nói đang lỗi") from e

        log.info("status=%s routes=%s", reply.status, ",".join(reply.routes))
        return Response(
            wav,
            media_type="audio/wav",
            headers={"X-Status": reply.status, "X-Routes": ",".join(reply.routes)},
        )

    return app
