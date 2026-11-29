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


def test_reasoning_is_returned_and_trace_only_on_request():
    result, _ = _extract({"reasoning": "אין זמן בדיווח.", "coordinates": []})
    assert result["reasoning"] == "אין זמן בדיווח."
    assert "trace" not in result


def test_trace_explains_every_decision():
    llm = FakeLLM({"event_time": "2024-01-01T10:00", "coordinates": ["714103/594828", "702818/3500548"]})
    result = DetailExtractor(llm, TimeResolver()).extract(REPORT, ANCHOR, trace=True)
    trace = result["trace"]
    assert trace["model"]["rung"] == "json_schema" and trace["model"]["reply"]["event_time"]
    assert trace["anchor"].startswith("insert_time: 2025-01-23T15:03")
    assert any("מחוץ לחלון" in step for step in trace["time_steps"])
    assert any("זמן הקליטה" in step for step in trace["time_steps"])
    steps = trace["coordinate_steps"]
    assert [s["source"] for s in steps] == ["text", "text", "model", "model"]
    assert steps[2]["kept"] and "כבר נמצא" in steps[2]["note"] and steps[2]["readings"] == []
    assert not steps[3]["kept"] and "המציא" in steps[3]["note"]
    orders = {(r["order"], r["in_region"]) for r in steps[0]["readings"]}
    assert orders == {("as_written", True), ("swapped", False)}
