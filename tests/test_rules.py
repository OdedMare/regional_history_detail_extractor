"""The cheap path: what the rules settle, and what they send to the model."""

from datetime import datetime

from app.bl import rules
from app.bl.clock import find_clocks, on_anchor_day
from app.bl.rules import coordinate_hints, time_rules

ANCHOR = datetime(2025, 1, 23, 15, 3)


def _codes(text):
    return [e.code for e in rules.run(text, ANCHOR).escalations]


# -- time -------------------------------------------------------------------

def test_no_time_words_is_insert_time_without_escalation():
    result = rules.run("*שומרון-* ז.א לעבר ר\"י על ציר 'אצבע', א.נ.א.נ.", ANCHOR)
    assert result.escalations == []
    assert result.time.value == ANCHOR and result.time.source == "insert_time"


def test_one_clock_is_resolved_by_rules():
    result = rules.run("ז.א בשעה 12:16 סמוך ליצהר", ANCHOR)
    assert result.escalations == []
    assert result.time.value == datetime(2025, 1, 23, 12, 16)
    assert result.time.source == "text_clock" and result.time.precision == "minute"


def test_the_same_clock_twice_is_one_clock():
    assert _codes("בשעה 12:16 ז.א. החשוד נתפס (12:16)") == []


def test_a_later_clock_is_yesterday():
    result = rules.run("בשעה 2330 ז.א", datetime(2025, 1, 23, 0, 10))
    assert result.time.value == datetime(2025, 1, 22, 23, 30)


def test_relative_words_escalate():
    for text in ("אמש בוצע ז.א", "הלילה נתפס חשוד", "לפני כשעה התקבל דיווח", "לפני 4 שעות",
                 "בשעות הבוקר", "בערב", "אתמול", "ביום שני", "לפנות בוקר", "ב-23.01",
                 "ב-27/02 בוצע", "15.03.25", "בשעה שמונה בערב", "מחר יתקיים", "5 בינואר"):
        assert "relative_time" in _codes(text), text


def test_several_clocks_escalate():
    reasons = rules.run("בשעה 20:30 ז.א, ובשעה 21:15 נעצרו", ANCHOR).escalations
    assert [e.code for e in reasons] == ["several_clocks"]
    assert reasons[0].evidence == "בשעה 20:30, בשעה 21:15"


def test_numbers_that_are_not_dates_do_not_escalate():
    assert _codes("גדוד 7037, כיפה 458, ק.ד 535, 32.47 אחוז, קו 145") == []


def test_before_as_a_place_does_not_escalate():
    assert _codes("נעצר לפני הכניסה ליישוב") == []


def test_clock_parsing():
    clocks = find_clocks("בשעה 2030 ואז 21:15, ב-1500 מטר, בשעה 25:00")
    assert [(c.hour, c.minute) for c in clocks] == [(20, 30), (21, 15)]
    assert on_anchor_day(clocks[0], ANCHOR) == datetime(2025, 1, 22, 20, 30)


# -- coordinates --------------------------------------------------------------

def test_a_read_coordinate_does_not_escalate():
    assert _codes("נ.צ 714103/594828 ו-714129/594675") == []
    assert _codes('נ"צ מלא N36 714103 3594828') == []


def test_unread_coordinate_text_escalates():
    for text in ("33°16'48\"N 35°34'12\"E", "36N 714103E 3594828N", 'נ"צ: ראו תמונה',
                 "בנקודה 714103 ליד הגדר", "UTM", "נקודת ציון לא ידועה"):
        assert "coordinate_hint" in _codes(text), text


def test_abbreviations_are_not_coordinate_markers():
    for text in ('*תמנ"צ* ירידת מתיישבים', 'פונה ע"ג טנ"צ לבית החולים', "נציג מת\"ק"):
        assert _codes(text) == [], text


def test_ambiguous_coordinate_escalates():
    assert "ambiguous_coordinate" in _codes("219000/626000")


def test_hint_evidence_shows_the_words():
    reasons = coordinate_hints.escalations("רחפן ב-33°16'48\"N", [])
    assert reasons[0].code == "coordinate_hint" and "33°16" in reasons[0].evidence


def test_time_words_regex_is_exported():
    assert time_rules.TIME_WORDS.search("אמש")
