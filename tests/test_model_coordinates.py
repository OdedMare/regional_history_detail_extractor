"""The model's structured coordinates, checked and converted by code."""

from app.bl.model_coordinates import check

JENIN = (32.4701, 35.2782)


def _item(raw, system="grid", zone=None, easting=None, northing=None, lat=None, lon=None):
    return {"raw": raw, "system": system, "zone": zone, "easting": easting,
            "northing": northing, "lat": lat, "lon": lon}


def _near(c, point, tolerance=0.001):
    return abs(c.lat - point[0]) < tolerance and abs(c.lon - point[1]) < tolerance


def test_utm_with_zone_and_labels():
    content = "נ\"צ מלא: 36N 714103E 3594828N"
    result = check(_item("36N 714103E 3594828N", "utm", 36, "714103", "3594828"), content)
    assert result.coordinate.grid == "UTM36N" and _near(result.coordinate, JENIN)


def test_spacing_and_bidi_marks_in_raw_are_forgiven():
    content = "נ.צ ‏N36  714103 3594828"
    assert check(_item("N36 714103 3594828", "utm", 36, "714103", "3594828"), content).coordinate


def test_grid_pair_any_separator():
    result = check(_item("714103;594828", "grid", None, "714103", "594828"), "ב-714103;594828")
    assert result.coordinate.grid == "UTM36N_SHORT"


def test_labels_reversed_by_the_model():
    content = "N3594828 E714103"
    result = check(_item("N3594828 E714103", "utm", 36, "714103", "3594828"), content)
    assert _near(result.coordinate, JENIN)


def test_geo_dms():
    content = "המיקום 32°28'12.3\"N 35°16'41.4\"E"
    result = check(_item("32°28'12.3\"N 35°16'41.4\"E", "geo", lat="32°28'12.3\"N",
                         lon="35°16'41.4\"E"), content)
    c = result.coordinate
    assert c.grid == "WGS84" and abs(c.lat - 32.470083) < 1e-5 and abs(c.lon - 35.278167) < 1e-5


def test_geo_degrees_decimal_minutes_and_hebrew_words():
    content = "צפון 32°28.205' מזרח 35°16.690'"
    result = check(_item(content, "geo", lat="צפון 32°28.205'", lon="מזרח 35°16.690'"), content)
    assert abs(result.coordinate.lat - 32.47008) < 1e-4


def test_geo_letters_decide_the_order():
    content = "35.2781E 32.4701N"
    result = check(_item(content, "geo", lat="35.2781E", lon="32.4701N"), content)
    assert _near(result.coordinate, (32.4701, 35.2781))


def test_neighbouring_country():
    content = "דמשק 33.5138, 36.2765"
    result = check(_item("33.5138, 36.2765", "geo", lat="33.5138", lon="36.2765"), content)
    assert result.coordinate.area == "extended"


def test_invented_coordinate_is_dropped():
    result = check(_item("702818/3500548", "grid", None, "702818", "3500548"), "ז.א סמוך ליצהר")
    assert result.coordinate is None and "המציא" in result.note


def test_completed_northing_is_dropped():
    # The report has 594828; the model "helpfully" wrote 3594828.
    result = check(_item("714103/594828", "grid", None, "714103", "3594828"), "714103/594828")
    assert result.coordinate is None and "לא כתובות" in result.note


def test_wrong_system_falls_back_to_the_digits():
    # The model called a shortened UTM pair ITM; ITM cannot read 714103.
    result = check(_item("714103/594828", "itm", None, "714103", "594828"), "714103/594828")
    assert result.coordinate.grid == "UTM36N_SHORT" and _near(result.coordinate, JENIN)


def test_a_written_zone_wins_when_it_lands_in_an_area():
    # Zone 37 puts these digits in eastern Syria: the report said 37, so 37 it is.
    result = check(_item("37N 714103 3594828", "utm", 37, "714103", "3594828"), "37N 714103 3594828")
    assert result.coordinate.grid == "UTM37N" and result.coordinate.area == "extended"
    assert any("UTM36N" in w for w in result.coordinate.warnings)  # the core reading is named


def test_a_written_zone_outside_every_area_falls_back():
    # Zone 38 puts them in Iraq, outside every area; the digits' own reading is used.
    result = check(_item("38N 714103 3594828", "utm", 38, "714103", "3594828"), "38N 714103 3594828")
    assert result.coordinate.grid == "UTM36N" and "אחרת" in result.note
    assert result.readings[0]["grid"] == "UTM38N" and result.readings[0]["area"] is None
