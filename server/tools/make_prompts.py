"""Tạo hai câu nói lưu sẵn trong thiết bị, dùng khi mất mạng hoặc khi chưa nghe thấy gì.

Chạy trong thư mục server/ sau khi đã đặt SPEECH_PROVIDER=google trong .env:
    python -m tools.make_prompts
"""

import asyncio
from pathlib import Path

from vocabus.config import load_settings
from vocabus.reply import NOT_UNDERSTOOD, OFFLINE
from vocabus.speech import make_speech

OUTPUT = Path(__file__).resolve().parents[2] / "firmware" / "data"


async def main() -> None:
    settings = load_settings()
    if settings.speech_provider != "google":
        raise SystemExit("Cần SPEECH_PROVIDER=google trong .env, vì chế độ mock không có giọng nói.")
    speech = make_speech(settings)
    OUTPUT.mkdir(exist_ok=True)
    for name, text in (("offline.wav", OFFLINE), ("not_understood.wav", NOT_UNDERSTOOD)):
        (OUTPUT / name).write_bytes(await speech.synthesize(text))
        print(f"Đã tạo {OUTPUT / name}")


if __name__ == "__main__":
    asyncio.run(main())
