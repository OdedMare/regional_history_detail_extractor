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


# -- a stated date with one clock (R19) ---------------------------------------

FORM = "*דיווח זיהוי*\nתאריך זיהוי -%s\nשעה - %s\nאיפה זיהה (ק.ד) - 224\nתיאור- 4 אנשים הולכים על השלוחה"


def test_form_date_and_clock_are_settled_by_rules():
    result = rules.run(FORM % ("21/9/23", "15:30"), datetime(2023, 9, 21, 16, 11))
    assert result.escalations == []
    assert result.time.value == datetime(2023, 9, 21, 15, 30)
    assert result.time.source == "text_clock" and result.time.expression == "21/9/23 15:30"


def test_a_report_sent_the_next_day_keeps_its_stated_date():
    # Sent on 29/09 about 28/9: the anchor's day would be wrong.
    result = rules.run(FORM % ("28/9/23", "16:17"), datetime(2023, 9, 29, 16, 51))
    assert result.escalations == [] and result.time.value == datetime(2023, 9, 28, 16, 17)


def test_stated_date_forms():
    anchor = datetime(2023, 10, 6, 16, 9)
    for written in ("6/10", "06/10/23", "6.10.2023", "06.10.23"):
        result = rules.run(FORM % (written, "16:07"), anchor)
        assert result.escalations == [], written
        assert result.time.value == datetime(2023, 10, 6, 16, 7), written


def test_a_bare_date_without_year_or_label_still_escalates():
    assert "relative_time" in _codes("ב-23.01 בשעה 12:00 ז.א")


def test_stated_date_out_of_window_escalates():
    assert "relative_time" in [e.code for e in rules.run(FORM % ("1/1/23", "15:30"),
                                                          datetime(2023, 9, 21, 16, 11)).escalations]


def test_stated_date_with_other_time_words_or_clocks_escalates():
    anchor = datetime(2023, 10, 8, 16, 51)
    assert "relative_time" in [e.code for e in rules.run(
        FORM % ("8/10", "16:17") + " מתחילת היום", anchor).escalations]
    assert "several_clocks" in [e.code for e in rules.run(
        FORM % ("8/10", "16:17") + " ושוב ב-17:40", anchor).escalations]


def test_two_stated_dates_escalate():
    text = "תאריך זיהוי - 5/10/23 שעה - 08:39, וגם 6/10/23"
    assert "relative_time" in [e.code for e in rules.run(text, datetime(2023, 10, 6, 9)).escalations]
