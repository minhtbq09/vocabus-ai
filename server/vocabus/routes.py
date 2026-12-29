"""Bước 2 và 3 của Matching Logic: tìm điểm đến rồi tra tuyến xe."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .text import normalize, strip_accents


# Tên đứng sau các từ này là nơi xuất phát, không phải điểm đến.
_ORIGIN_RE = re.compile(
    r"\b(?:từ|tu|đang ở|dang o|đang đứng|dang dung|đang đứng ở|dang dung o)"
    r"(?: (?:gần|gan))?(?: (?:phố|pho|đường|duong|ga|khu|bến|ben))?$"
)
# "bệnh viện Nguyễn Trãi" không phải là đường Nguyễn Trãi.
_KIND_RE = re.compile(
    r"\b(bệnh viện|benh vien|viện|vien|trường|truong|đại học|dai hoc|chợ"
    r"|công viên|cong vien|sân vận động|san van dong|khu đô thị|khu do thi)$"
)


def _is_other_kind(words_before: list[str], place: "Place") -> bool:
    """Từ chỉ loại địa điểm đứng ngay trước tên có trái với địa điểm này không."""
    kind = _KIND_RE.search(" ".join(words_before))
    return bool(kind) and strip_accents(kind[1]) not in strip_accents(normalize(place.name))


def sound_key(word: str) -> str:
    """Gộp các âm hay bị nghe lẫn: "bác" và "bát", "lương" và "lươn", "giám" và "dám"."""
    word = strip_accents(word).replace("y", "i")
    word = re.sub(r"^(?:gi(?=[aeiou])|r)", "d", word)
    word = re.sub(r"^s", "x", word)
    word = re.sub(r"ng$", "n", word)
    return re.sub(r"c$", "t", word)


@dataclass(frozen=True)
class Place:
    id: str
    name: str
    aliases: tuple[str, ...]


    is_stop: bool


@dataclass(frozen=True)
class Route:
    number: str
    name: str
    places: frozenset[str]


@dataclass(frozen=True)
class Trip:
    """Cách đi: các tuyến đi thẳng, hoặc một lần chuyển xe."""

    destination: Place
    direct: tuple[Route, ...] = ()
    first: Route | None = None
    transfer_at: Place | None = None
    second: Route | None = None

    @property
    def found(self) -> bool:
        return bool(self.direct) or self.first is not None


def _route_order(route: Route) -> tuple:
    digits = re.search(r"\d+", route.number)
    return (int(digits.group()) if digits else 9999, route.number)


class RouteDatabase:
    def __init__(self, data: dict):
        self.places = {
            p["id"]: Place(
                id=p["id"],
                name=p["name"],
                aliases=tuple(
                    dict.fromkeys(normalize(a) for a in [p["name"], *p.get("aliases", [])])
                ),
                is_stop=p.get("type") == "stop",
            )
            for p in data["places"]
        }
        self._exact: dict[str, Place] = {}
        self._by_sound: dict[str, Place] = {}
        longest = 0
        for place in self.places.values():
            for alias in place.aliases:
                words = alias.split()
                longest = max(longest, len(words))
                self._exact.setdefault("".join(words), place)
                self._by_sound.setdefault("".join(map(sound_key, words)), place)
        # Cộng 2 vì máy có thể nghe một tên thành nhiều tiếng hơn, ví dụ "ga mu đa".
        self._max_words = longest + 2
        self.routes = sorted(
            (
                Route(r["number"].upper(), r["name"], frozenset(r["places"]))
                for r in data["routes"]
            ),
            key=_route_order,
        )
        for route in self.routes:
            unknown = route.places - self.places.keys()
            if unknown:
                raise ValueError(f"Tuyến {route.number} dùng địa điểm chưa khai báo: {unknown}")

    @classmethod
    def load(cls, path: Path) -> "RouteDatabase":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))



    def find_destination(self, text: str) -> Place | None:
        """Nhận câu đã bỏ từ thừa, trả về điểm đến hoặc None."""
        words = normalize(text).split()
        # Lượt 1 so đúng từng chữ. Lượt 2 bỏ dấu và gộp các âm hay bị nghe lẫn.
        for index, key in ((self._exact, str), (self._by_sound, sound_key)):
            destinations = [
                (start, place)
                for start, place in self._matches(words, index, key)
                if not _ORIGIN_RE.search(" ".join(words[:start]))
            ]
            if destinations:
                return max(destinations, key=lambda m: m[0])[1]
        return None

    def _matches(self, words: list[str], index: dict[str, Place], key) -> list[tuple[int, Place]]:
        """Tìm mọi địa điểm trong câu. Nếu hai tên chồng lên nhau thì giữ tên dài hơn."""
        keys = [key(w) for w in words]
        found = []
        for start in range(len(keys)):
            for end in range(start + 1, min(start + self._max_words, len(keys)) + 1):
                place = index.get("".join(keys[start:end]))
                if place and not _is_other_kind(words[:start], place):
                    found.append((start, end, place))

        found.sort(key=lambda m: m[0] - m[1])
        kept: list[tuple[int, int, Place]] = []
        for start, end, place in found:
            if all(end <= s or start >= e for s, e, _ in kept):
                kept.append((start, end, place))
        return [(start, place) for start, _, place in kept]

    def plan(self, destination: Place, stop_routes: tuple[str, ...] = ()) -> Trip:
        here = [r for r in self.routes if not stop_routes or r.number in stop_routes]
        direct = tuple(r for r in here if destination.id in r.places)
        if direct or not stop_routes:
            return Trip(destination, direct=direct)

        for second in self.routes:
            if destination.id not in second.places:
                continue
            for first in here:
                shared = [p for p in first.places & second.places if self.places[p].is_stop]
                if shared:
                    return Trip(
                        destination,
                        first=first,
                        transfer_at=self.places[min(shared)],
                        second=second,
                    )
        return Trip(destination)
