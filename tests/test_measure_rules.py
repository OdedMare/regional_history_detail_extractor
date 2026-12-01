"""`measure_rules` reads both WhatsApp export formats."""

from datetime import datetime

from app.measure_rules import messages

IOS = ("[17/12/2018, 1:39:30] קבוצה: ‎Messages and calls are end-to-end encrypted.\n"
       "‎[21/09/2023, 16:11:29] ~ name: ‎image omitted\n"
       "[21/09/2023, 16:11:30] ~ name: פורמט דיווח חדש:\nתאריך זיהוי -21/9/23\nשעה - 15:30\n"
       "[01/10/2023, 13:17:37] ~ name: ‎This message was deleted.\n"
       "[06/10/2023, 15:50:27] ~ name: הדיווח לא נכון, מבקשת לחבר לחמל ‎<This message was edited>\n")
ANDROID = "23.1.2025, 15:03 - ‏‪+972 52‬‏: *שומרון-* ז.א לעבר ר\"י על ציר\n"


def test_ios_export():
    found = list(messages(IOS))
    assert [anchor for anchor, _ in found] == [datetime(2023, 9, 21, 16, 11),
                                               datetime(2023, 10, 6, 15, 50)]
    assert found[0][1].startswith("פורמט דיווח חדש:\nתאריך זיהוי")
    assert "edited" not in found[1][1]


def test_android_export():
    assert list(messages(ANDROID)) == [(datetime(2025, 1, 23, 15, 3), '*שומרון-* ז.א לעבר ר"י על ציר')]
