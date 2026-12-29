import json
import zipfile

import pytest

from tools.import_gtfs import convert
from vocabus.config import SERVER_DIR
from vocabus.reply import NOT_FOUND, answer
from vocabus.routes import RouteDatabase
from vocabus.text import remove_fillers


@pytest.fixture(scope="module")
def db():
    return RouteDatabase.load(SERVER_DIR / "data/routes.sample.json")


def test_fillers_are_removed_but_street_names_survive():
    assert remove_fillers("À, cháu ơi, cho bà hỏi đi phố Bà Triệu thì đi xe nào nhỉ?") == (
        "đi phố bà triệu đi xe nào"
    )


@pytest.mark.parametrize(
    "question, destination, routes",
    [

        ("Tôi muốn đến viện Mắt thì đi xe nào?", "Bệnh viện Mắt Trung ương", ("38",)),
        ("cháu ơi cho bà hỏi đi bến xe Giáp Bát", "Bến xe Giáp Bát", ("29",)),

        ("từ bến xe Giáp Bát đến Mỹ Đình đi xe gì", "Bến xe Mỹ Đình", ("30",)),
        ("muốn về Mỹ Đình từ Giáp Bát", "Bến xe Mỹ Đình", ("30",)),

        ("di ben xe giap bat", "Bến xe Giáp Bát", ("29",)),
        ("đi phố Bà Triệu", "đường Bà Triệu", ("38",)),
        ("cho ông hỏi đi Nguyễn Trãi", "đường Nguyễn Trãi", ("29", "60A")),
    ],
)
def test_questions(db, question, destination, routes):
    reply = answer(question, db)
    assert (reply.status, reply.destination, reply.routes) == ("found", destination, routes)


def test_unknown_place(db):
    reply = answer("cho bà hỏi đi Sa Pa", db)
    assert (reply.status, reply.text) == ("not_found", NOT_FOUND)


@pytest.mark.parametrize(
    "question",
    [
        "đi bệnh viện Bạch Mai",
        "đi Thanh Xuân",
        "đi phố Nguyễn Xí",
        "đi bệnh viện Thanh Nhàn",
        "đi bệnh viện Nguyễn Trãi",
        "đi chợ Minh Khai",
        "đang ở Giáp Bát muốn đi Sa Pa",
    ],
)
def test_similar_names_do_not_give_a_wrong_bus(db, question):
    assert answer(question, db).status == "not_found"


@pytest.mark.parametrize(
    "question, destination",
    [
        ("đi bến xe giáp bác", "Bến xe Giáp Bát"),
        ("đi lê văn lươn", "đường Lê Văn Lương"),
        ("đi hoàng minh dám", "đường Hoàng Minh Giám"),
        ("đi khu đô thị ga mu đa", "Khu đô thị Gamuda"),
        ("tu giap bat den my dinh", "Bến xe Mỹ Đình"),
    ],
)
def test_misheard_names_are_still_found(db, question, destination):
    assert answer(question, db).destination == destination


@pytest.mark.parametrize("transcript", ["", "   ", "à ờ cháu ơi"])
def test_nothing_understood(db, transcript):
    assert answer(transcript, db).status == "not_understood"


def test_route_not_serving_this_stop_is_not_suggested(db):
    reply = answer("đi viện Mắt", db, stop_routes=("85", "30", "60A", "29"))
    assert (reply.status, reply.text) == ("not_found", NOT_FOUND)


def _small_db(shared_type):
    return RouteDatabase(
        {
            "places": [
                {"id": "a", "name": "Chợ A", "type": "stop"},
                {"id": "x", "name": "Điểm X", "type": shared_type},
                {"id": "b", "name": "Chợ B", "type": "stop"},
            ],
            "routes": [
                {"number": "1", "name": "", "places": ["a", "x"]},
                {"number": "2", "name": "", "places": ["x", "b"]},
            ],
        }
    )


def test_transfer_at_a_shared_stop():
    reply = answer("đi chợ B", _small_db("stop"), ("1",), luggage_reminder=False)
    assert reply.routes == ("1", "2")
    assert reply.text == "Ông bà đi xe số 1 đến Điểm X, rồi chuyển sang xe số 2 để đến Chợ B ạ."


def test_no_transfer_when_only_a_street_is_shared():
    assert answer("đi chợ B", _small_db("street"), ("1",)).status == "not_found"


def test_gtfs_import(tmp_path):
    path = tmp_path / "g.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("stops.txt", "\ufeffstop_id,stop_name\n1,Bến xe Giáp Bát\n2,Chợ Mơ\n3,Chợ Mơ\n")
        z.writestr("routes.txt", "route_id,route_short_name,route_long_name\nr1,08,Tuyến thử\n")
        z.writestr("trips.txt", "route_id,trip_id\nr1,t1\nr1,t2\n")
        z.writestr("stop_times.txt", "trip_id,stop_id,stop_sequence\nt1,1,1\nt1,2,2\nt2,3,1\n")
    data = json.loads(json.dumps(convert(path, "thử")))
    assert len(data["places"]) == 2
    assert answer("đi Giáp Bát", RouteDatabase(data)).routes == ("08",)
