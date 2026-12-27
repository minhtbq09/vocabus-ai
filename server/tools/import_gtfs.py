"""Đổi một tệp GTFS (.zip) thành tệp dữ liệu tuyến cho VocaBus AI.

GTFS là định dạng chung mà nhiều thành phố dùng để công bố tuyến xe và điểm dừng.

    python tools/import_gtfs.py hanoi_gtfs_am.zip data/routes.gtfs.json --source "Tên nguồn, năm, giấy phép"
"""

import argparse
import csv
import io
import json
import re
import zipfile
from collections import defaultdict
from pathlib import Path


def read_table(archive: zipfile.ZipFile, name: str):

    member = next((n for n in archive.namelist() if n.split("/")[-1] == name), None)
    if member is None:
        raise SystemExit(f"Tệp zip thiếu {name}")
    with archive.open(member) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"))


def convert(zip_path: Path, source: str) -> dict:
    with zipfile.ZipFile(zip_path) as archive:
        stop_names = {
            s["stop_id"]: " ".join(s["stop_name"].split()) for s in read_table(archive, "stops.txt")
        }
        routes = {r["route_id"]: r for r in read_table(archive, "routes.txt")}
        trip_route = {t["trip_id"]: t["route_id"] for t in read_table(archive, "trips.txt")}
        route_stops: dict[str, set[str]] = defaultdict(set)
        for row in read_table(archive, "stop_times.txt"):
            route_id = trip_route.get(row["trip_id"])
            if route_id in routes and stop_names.get(row["stop_id"]):
                route_stops[route_id].add(row["stop_id"])


    ids: dict[str, str] = {}
    places = []
    for name in sorted({stop_names[s] for stops in route_stops.values() for s in stops}):
        ids[name] = f"stop-{len(places) + 1}"
        short = re.sub(r"^(bến xe|đối diện|điểm trung chuyển)\s+", "", name, flags=re.I)
        aliases = [short] if short != name and len(short.split()) >= 2 else []
        places.append({"id": ids[name], "name": name, "type": "stop", "aliases": aliases})


    merged: dict[str, dict] = {}
    for route_id, stops in route_stops.items():
        row = routes[route_id]
        number = (row.get("route_short_name") or row.get("route_long_name") or route_id).strip()
        route = merged.setdefault(
            number, {"number": number, "name": row.get("route_long_name", ""), "places": set()}
        )
        route["places"] |= {ids[stop_names[s]] for s in stops}
    for route in merged.values():
        route["places"] = sorted(route["places"])

    return {
        "_about": {"source": source, "converted_from": zip_path.name},
        "places": places,
        "routes": sorted(merged.values(), key=lambda r: r["number"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gtfs_zip", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", required=True, help="Tên nguồn, năm và giấy phép của dữ liệu")
    args = parser.parse_args()
    data = convert(args.gtfs_zip, args.source)
    args.output.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Đã ghi {len(data['routes'])} tuyến, {len(data['places'])} điểm dừng vào {args.output}")


if __name__ == "__main__":
    main()
