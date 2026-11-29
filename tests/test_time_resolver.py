from datetime import datetime

from app.bl.time_resolver import TimeResolver

ANCHOR = datetime(2025, 1, 23, 15, 3)
R = TimeResolver()


def _reply(event_time, expression=None, precision="minute"):
    return {"event_time": event_time, "time_expression": expression, "precision": precision}


def test_model_time_is_kept():
    result = R.resolve(_reply("2025-01-23T08:00", "בשעות הבוקר", "part_of_day"), "", ANCHOR)
    assert result.value == datetime(2025, 1, 23, 8, 0)
    assert result.source == "text" and result.precision == "part_of_day"


def test_offset_is_converted_to_local():
    result = R.resolve(_reply("2025-01-23T10:00:00Z"), "", ANCHOR)
    assert result.value == datetime(2025, 1, 23, 12, 0)


def test_date_only_is_day_precision():
    result = R.resolve(_reply("2025-01-22", "אתמול", "unknown"), "", ANCHOR)
    assert result.value == datetime(2025, 1, 22) and result.precision == "day"


def test_out_of_window_falls_back_to_insert_time():
    result = R.resolve(_reply("2024-03-01T10:00"), "", ANCHOR)
    assert result.value == ANCHOR and result.source == "insert_time"
    assert result.warnings


def test_garbage_falls_back_to_clock_in_text():
    result = R.resolve(_reply("yesterday-ish"), "ז.א בשעה 2030 סמוך ליצהר", ANCHOR)
    assert result.value == datetime(2025, 1, 22, 20, 30)
    assert result.source == "text_clock"


def test_clock_earlier_today():
    result = R.resolve(_reply(None), "האירוע התרחש בשעה 12:16", ANCHOR)
    assert result.value == datetime(2025, 1, 23, 12, 16)


def test_bare_number_after_bet_is_not_a_time():
    result = R.resolve(_reply(None), "נמצאו ב-1500 מטר", ANCHOR)
    assert result.source == "insert_time"


def test_no_time_uses_insert_time():
    result = R.resolve(_reply(None, None, "unknown"), "חזל\"ש", ANCHOR)
    assert result.value == ANCHOR and result.source == "insert_time"


def test_no_anchor_no_time():
    result = R.resolve(_reply(None), "", None)
    assert result.value is None and result.source == "none"
