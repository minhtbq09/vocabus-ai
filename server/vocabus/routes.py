"""Bước 2 và 3 của Matching Logic: tìm điểm đến rồi tra tuyến xe."""

import json
import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from .text import normalize, strip_accents


_ORIGIN_RE = re.compile(r"\b(?:từ|đang ở|đang đứng ở)(?: (?:phố|đường))?$")
FUZZY_THRESHOLD = 0.86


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
        text = normalize(text)
        matches = self._exact_matches(text)
        if not matches:
            return self._fuzzy_match(text)
        destinations = [m for m in matches if not _ORIGIN_RE.search(text[: m[0]].rstrip())]

        return max(destinations or matches, key=lambda m: m[0])[2]

    def _exact_matches(self, text: str) -> list[tuple[int, int, Place]]:
        found = []
        for place in self.places.values():
            for alias in place.aliases:
                for m in re.finditer(rf"\b{re.escape(alias)}\b", text):
                    found.append((m.start(), m.end(), place))

        found.sort(key=lambda m: m[0] - m[1])
        kept: list[tuple[int, int, Place]] = []
        for start, end, place in found:
            if all(end <= s or start >= e for s, e, _ in kept):
                kept.append((start, end, place))
        return kept

    def _fuzzy_match(self, text: str) -> Place | None:
        """Chịu được lỗi nhận dạng nhỏ, ví dụ thiếu dấu hoặc sai một chữ cái."""
        words = strip_accents(text).split()
        best_score, best_place = 0.0, None
        for place in self.places.values():
            for alias in place.aliases:
                target = strip_accents(alias)
                size = len(target.split())
                for i in range(len(words) - size + 1):
                    window = " ".join(words[i : i + size])
                    score = SequenceMatcher(None, window, target).ratio()
                    if score > best_score:
                        best_score, best_place = score, place
        return best_place if best_score >= FUZZY_THRESHOLD else None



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
