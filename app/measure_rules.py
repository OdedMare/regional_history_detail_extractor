"""How much the rules settle without the model, on a WhatsApp export.

    python -m app.measure_rules path/to/export.txt [--samples 25]

Prints how many reports the rules settle, why the rest would go to the
model, and a random sample of reports the rules settled with no time words
-- the place to look for a time word `TIME_WORDS` misses (R18). Reads the
file locally; calls no model and no database. The export itself is never
committed.
"""

import argparse
import collections
import random
import re
from datetime import datetime

from app.bl import rules

# Android: "23.1.2025, 15:03 - name: text"; iOS: "[23/01/2025, 15:03:12] name: text".
_START = r"\[?\d{1,2}[./]\d{1,2}[./]\d{4}, \d{1,2}:\d{2}(?::\d{2})?(?:\] | - )"
_LINE = re.compile(r"\n(?=" + _START + ")")
_MESSAGE = re.compile(
    r"\[?(\d{1,2})[./](\d{1,2})[./](\d{4}), (\d{1,2}):(\d{2})(?::\d{2})?(?:\] | - )[^:]+: (.*)", re.S)
_INVISIBLE = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_SKIP = ("הודעה זו נמחקה", "This message was deleted", " omitted", "opened a voice chat",
         "created this group", " added you", "end-to-end encrypted")
_EDITED = re.compile(r"<(?:ההודעה נערכה|This message was edited)>")


def messages(text: str):
    for part in _LINE.split(_INVISIBLE.sub("", text)):
        match = _MESSAGE.match(part)
        if not match or any(skip in match.group(6) for skip in _SKIP):
            continue
        day, month, year, hour, minute, body = match.groups()
        body = _EDITED.sub("", body).strip()
        if len(body) > 15:
            yield datetime(int(year), int(month), int(day), int(hour), int(minute)), body


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("export")
    parser.add_argument("--samples", type=int, default=25)
    args = parser.parse_args()
    with open(args.export, encoding="utf-8") as handle:
        reports = list(messages(handle.read()))
    codes, sources, unexplained = collections.Counter(), collections.Counter(), []
    for anchor, body in reports:
        result = rules.run(body, anchor)
        if result.escalations:
            codes.update({e.code for e in result.escalations})
        else:
            sources[result.time.source] += 1
            if result.time.source == "insert_time":
                unexplained.append(body)
    settled = sum(sources.values())
    print("reports %d | settled by rules %d (%.1f%%) | to the model %d" % (
        len(reports), settled, 100.0 * settled / max(1, len(reports)), len(reports) - settled))
    print("rules time sources:", dict(sources))
    print("escalation reasons:", dict(codes))
    print("\nsample settled with insert_time -- look for a missed time word:")
    for body in random.Random(1).sample(unexplained, min(args.samples, len(unexplained))):
        print("  *", body[:140].replace("\n", " "))


if __name__ == "__main__":
    main()
