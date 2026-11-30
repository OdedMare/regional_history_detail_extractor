from datetime import datetime

from app.bl.extractor import DetailExtractor
from app.bl.time_resolver import TimeResolver
from tests.fakes import FakeLLM

ANCHOR = datetime(2025, 1, 23, 15, 3)
REPORT = ("*מנשה התקפי*\nבמהלך מבצע חטיבתי 'חומת ברזל' במ\"פ ג'נין, נפל רוכש ב-2 נ.צ "
          "אופציונליים: 714103/594828\n714129/594675\nעתודה חטיבתית תבצע סריקות ב-2 הנקודות.")


def _extract(reply, content=REPORT, anchor=ANCHOR):
    """The model path, forced: these tests are about checking the model's reply."""
    llm = FakeLLM(reply)
    return DetailExtractor(llm, TimeResolver()).extract(content, anchor, mode="model"), llm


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
    result = DetailExtractor(llm, TimeResolver()).extract(REPORT, ANCHOR, trace=True, mode="model")
    trace = result["trace"]
    assert trace["model"]["rung"] == "json_schema" and trace["model"]["reply"]["event_time"]
    assert trace["anchor"].startswith("insert_time: 2025-01-23T15:03")
    assert any("מחוץ לחלון" in step for step in trace["time_steps"])
    assert any("זמן הקליטה" in step for step in trace["time_steps"])
    steps = trace["coordinate_steps"]
    assert [s["source"] for s in steps] == ["text", "text", "model", "model"]
    assert steps[2]["kept"] and "כבר נמצא" in steps[2]["note"] and steps[2]["readings"] == []
    assert not steps[3]["kept"] and "המציא" in steps[3]["note"]
    orders = {(r["order"], r["in_region"], r["chosen"]) for r in steps[0]["readings"]}
    assert orders == {("as_written", True, True), ("swapped", False, False)}


def test_formats_only_the_model_reads():
    content = "נ\"צ מלא: 36N 714103E 3594828N, ומקור שני: 32°28'12.3\"N 35°16'41.4\"E"
    reply = {"coordinates": [
        {"raw": "36N 714103E 3594828N", "system": "utm", "zone": 36,
         "easting": "714103", "northing": "3594828", "lat": None, "lon": None},
        {"raw": "32°28'12.3\"N 35°16'41.4\"E", "system": "geo", "zone": None,
         "easting": None, "northing": None, "lat": "32°28'12.3\"N", "lon": "35°16'41.4\"E"},
    ]}
    result = DetailExtractor(FakeLLM(reply), TimeResolver()).extract(content, ANCHOR, trace=True,
                                                                       mode="model")
    grids = [c["grid"] for c in result["location"]["coordinates"]]
    assert grids == ["UTM36N", "WGS84"]
    assert all(c["area"] == "core" for c in result["location"]["coordinates"])
    steps = result["trace"]["coordinate_steps"]
    assert [s["source"] for s in steps] == ["model", "model"]
    assert all("פספסה" in s["note"] for s in steps)


def test_auto_settles_simple_reports_without_the_model():
    llm = FakeLLM({})
    result = DetailExtractor(llm, TimeResolver()).extract(REPORT, ANCHOR, trace=True)
    assert llm.calls == []
    assert result["method"] == "rules" and result["escalated_because"] == []
    assert result["location"]["location_text"] is None and result["reasoning"] is None
    assert len(result["location"]["coordinates"]) == 2
    assert result["trace"]["model"] is None and result["trace"]["system_prompt"] is None


def test_auto_calls_the_model_with_the_reasons():
    llm = FakeLLM({"event_time": "2025-01-22T21:00", "time_expression": "אמש",
                   "location_text": "סמוך ליצהר"})
    result = DetailExtractor(llm, TimeResolver()).extract("אמש בוצע ז.א סמוך ליצהר", ANCHOR,
                                                         trace=True)
    assert len(llm.calls) == 1 and result["method"] == "model"
    assert result["escalated_because"] == [{"code": "relative_time", "evidence": "אמש"}]
    assert result["event_time"] == "2025-01-22T21:00"
    assert result["trace"]["decision"][-1] == "← לכן המודל נקרא"


def test_rules_mode_never_calls_the_model():
    llm = FakeLLM({})
    result = DetailExtractor(llm, TimeResolver()).extract("אמש בוצע ז.א", ANCHOR, mode="rules")
    assert llm.calls == [] and result["needs_model"] is True and result["method"] == "rules"


def test_model_mode_is_forced():
    llm = FakeLLM({})
    result = DetailExtractor(llm, TimeResolver()).extract("חזל\"ש", ANCHOR, mode="model")
    assert len(llm.calls) == 1
    assert result["escalated_because"] == [{"code": "forced", "evidence": "mode=model"}]
