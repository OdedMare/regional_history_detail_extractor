from app.bl.coordinates import digits_in, find_coordinates, to_wkt


def _one(text):
    found = find_coordinates(text)
    assert len(found) == 1, found
    return found[0]


def test_short_utm_is_jenin():
    c = _one("נפל רוכש ב-2 נ.צ אופציונליים: 714103/594828")
    assert c.grid == "UTM36N_SHORT"
    assert abs(c.lat - 32.4701) < 1e-3 and abs(c.lon - 35.2782) < 1e-3
    assert c.northing == 3594828


def test_two_points_on_two_lines():
    found = find_coordinates("נ.צ אופציונליים: 714103/594828\n714129/594675\nעתודה")
    assert [c.raw for c in found] == ["714103/594828", "714129/594675"]
    assert to_wkt(found).startswith("MULTIPOINT((35.278")


def test_full_utm_is_hebron():
    c = _one("ב 702818/3500548")
    assert c.grid == "UTM36N" and abs(c.lat - 31.6222) < 1e-3


def test_comma_separator():
    assert _one("נ.צ - 715236,588212").grid == "UTM36N_SHORT"


def test_northing_first_is_read_the_same():
    assert _one("נ.צ 594828/714103").key() == _one("714103/594828").key()


def test_whitespace_pair_only_after_a_marker():
    assert _one('נ"צ 714103 594828').grid == "UTM36N_SHORT"
    assert find_coordinates("נתפסו 714103 594828 פריטים") == []


def test_itm():
    c = _one("ITM 219000/626000")
    assert c.grid == "ITM" and 31.6 < c.lat < 31.8 and 35.1 < c.lon < 35.3
    assert c.area == "core"


def test_decimal_degrees_either_order():
    assert _one("32.4700, 35.2781").grid == "WGS84"
    assert _one("35.2781/32.4700").key() == _one("32.4700, 35.2781").key()


def test_not_coordinates():
    text = "טלפון 052-924-1827 ביום 23.1.2025 קו 145 גדוד 7037 כיפה 458 ק.ד 535"
    assert find_coordinates(text) == []


def test_outside_every_area_is_ignored():
    # Shortened UTM lands in Saudi Arabia; no other reading fits.
    assert find_coordinates("999999/100000") == []


def test_more_separators():
    for text in ("714103;594828", "714103-594828", "714103 – 594828", "714103:594828", "714103_594828"):
        assert _one(text).key() == _one("714103/594828").key(), text


def test_written_zone_is_used():
    assert _one("N36 714103 3594828").grid == "UTM36N"
    assert _one("n36 0714103 3594828").grid == "UTM36N"
    assert _one("UTM 36N: 714103/3594828").area == "core"
    syria = _one("נ.צ 37N 300000 3700000")
    assert syria.grid == "UTM37N" and syria.area == "extended"
    assert abs(syria.lat - 33.42) < 0.01 and abs(syria.lon - 36.85) < 0.01


def test_a_unit_number_is_not_a_zone():
    assert _one("גדוד 92 714103/594828").grid == "UTM36N_SHORT"


def test_neighbouring_countries():
    damascus = _one("33.5138, 36.2765")
    assert damascus.area == "extended"
    beirut = _one("33.8938, 35.5018")
    assert beirut.area == "extended"


def test_core_wins_and_the_other_reading_is_named():
    jerusalem = _one("219000/626000")
    assert jerusalem.grid == "ITM" and jerusalem.area == "core"
    assert any("UTM36N_SHORT" in w for w in jerusalem.warnings)  # also fits in Sinai


def test_user_examples():
    itm = _one("234500-444444")
    assert itm.grid == "ITM" and itm.area == "core"
    assert find_coordinates("123456;123455") == []  # northing south of every area


def test_single_point_wkt():
    assert to_wkt(find_coordinates("714103/594828")) == "POINT(35.2781560 32.4700770)"
    assert to_wkt([]) is None


def test_digits_in():
    c = _one("714103/594828")
    assert digits_in("נ.צ 714103 , 594828", c)
    assert not digits_in("נ.צ 714103", c)


def test_explain_lists_every_reading():
    from app.bl.coordinates import explain

    readings = explain("714103/594828")
    assert [(r["order"], r["grid"], r["area"]) for r in readings] == [
        ("as_written", "UTM36N_SHORT", "core"), ("swapped", "UTM36N_SHORT", None)]
    assert explain("32.4700, 35.2781")[0]["in_region"] is True
    assert explain("hello") == []


def test_every_grid_carries_utm():
    short = _one("נ.צ 714103/594828")
    assert (short.utm_zone, short.utm_easting, short.utm_northing) == (36, 714103, 3594828)
    wgs = _one("32.470077, 35.278156")
    assert wgs.utm_zone == 36
    assert abs(wgs.utm_easting - 714103) <= 2 and abs(wgs.utm_northing - 3594828) <= 2
    itm = _one("ITM 220000/630000")
    assert itm.utm_zone == 36 and itm.utm_easting > 0 and 3_400_000 < itm.utm_northing < 3_600_000
    assert {"utm_zone", "utm_easting", "utm_northing"} <= set(itm.as_dict())
