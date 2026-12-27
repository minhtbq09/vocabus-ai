"""Bước 4 của Matching Logic: soạn câu trả lời."""

from dataclasses import dataclass

from .routes import RouteDatabase, Trip
from .text import remove_fillers

NOT_FOUND = "Điểm đến này hiện không có tuyến đi qua."
NOT_UNDERSTOOD = "Dạ cháu nghe chưa rõ, ông bà nói chậm lại tên điểm đến giúp cháu nhé."
OFFLINE = "Dạ máy đang mất kết nối mạng. Ông bà xem giúp cháu bảng giấy ở trạm nhé."
LUGGAGE = "Ông bà nhớ mang theo đồ đạc nhé."


@dataclass(frozen=True)
class Reply:
    status: str
    text: str
    transcript: str = ""
    destination: str = ""
    routes: tuple[str, ...] = ()


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " hoặc " + items[-1]


def _sentence(trip: Trip) -> str:
    place = trip.destination.name
    if trip.direct:
        numbers = _join([r.number for r in trip.direct[:3]])
        return f"Ông bà đứng chờ xe số {numbers}, xe đi qua {place} ạ."
    return (
        f"Ông bà đi xe số {trip.first.number} đến {trip.transfer_at.name}, "
        f"rồi chuyển sang xe số {trip.second.number} để đến {place} ạ."
    )


def answer(
    transcript: str,
    db: RouteDatabase,
    stop_routes: tuple[str, ...] = (),
    luggage_reminder: bool = True,
) -> Reply:
    text = remove_fillers(transcript)
    if not text:
        return Reply("not_understood", NOT_UNDERSTOOD, transcript)

    destination = db.find_destination(text)
    if destination is None:
        return Reply("not_found", NOT_FOUND, transcript)

    trip = db.plan(destination, stop_routes)
    if not trip.found:
        return Reply("not_found", NOT_FOUND, transcript, destination.name)

    sentence = _sentence(trip)
    if luggage_reminder:
        sentence += " " + LUGGAGE
    routes = trip.direct[:3] or (trip.first, trip.second)
    return Reply("found", sentence, transcript, destination.name, tuple(r.number for r in routes))
