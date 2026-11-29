from datetime import datetime

from app.bl.extractor import DetailExtractor
from app.bl.time_resolver import TimeResolver
from tests.fakes import FakeLLM

ANCHOR = datetime(2025, 1, 23, 15, 3)
REPORT = ("*מנשה התקפי*\nבמהלך מבצע חטיבתי 'חומת ברזל' במ\"פ ג'נין, נפל רוכש ב-2 נ.צ "
          "אופציונליים: 714103/594828\n714129/594675\nעתודה חטיבתית תבצע סריקות ב-2 הנקודות.")


def _extract(reply, content=REPORT, anchor=ANCHOR):
    llm = FakeLLM(reply)
    return DetailExtractor(llm, TimeResolver()).extract(content, anchor), llm


def test_full_result_shape():
    result, llm = _extract({
        "event_time": None, "time_expression": None, "precision": "unknown",
        "coordinates": ["714103/594828", "714129/594675"],
        "location_text": "במ\"פ ג'נין",
    })
    assert result["event_time"] == "2025-01-23T15:03"
    assert result["time"]["source"] == "insert_time"
    assert len(result["location"]["coordinates"]) == 2
    assert result["location"]["geo_wkt"].startswith("MULTIPOINT")
    assert result["location"]["location_text"] == "במ\"פ ג'נין"
    assert "יום חמישי" in llm.calls[0][1] and "2025-01-23T15:03" in llm.calls[0][1]


def test_text_coordinates_found_even_if_model_misses_them():
    result, _ = _extract({"coordinates": []})
    assert len(result["location"]["coordinates"]) == 2


def test_invented_coordinate_is_dropped():
    result, _ = _extract({"coordinates": ["702818/3500548"]}, content="ז.א סמוך ליצהר")
    assert result["location"]["coordinates"] == []
    assert result["location"]["geo_wkt"] is None
    assert any("not in the report" in w for w in result["warnings"])


def test_model_reads_a_coordinate_the_regex_needs_help_with():
    content = "נ.צ:\n714103\n594828"
    result, _ = _extract({"coordinates": ["714103/594828"]}, content=content)
    assert len(result["location"]["coordinates"]) == 1


def test_model_time_is_used():
    result, _ = _extract({"event_time": "2025-01-23T08:00", "time_expression": "בשעות הבוקר",
                          "precision": "part_of_day", "coordinates": []})
    assert result["event_time"] == "2025-01-23T08:00"
    assert result["time"]["expression"] == "בשעות הבוקר"
