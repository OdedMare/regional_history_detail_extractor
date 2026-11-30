"""Coordinate-like text the regex scan did not explain -- or nothing.

A hint is explained when it lies inside a coordinate the scan found (or,
for a marker such as נ"צ, right before one). An unexplained hint sends the
report to the model, which reads any notation (R16). A coordinate the scan
read but with another reading in an area (an `ambiguous` warning) goes too.
"""

import re
from typing import List, Tuple

from app.bl.coordinates import Coordinate
from app.bl.rules.escalation import Escalation

_HINTS = (
    re.compile(r"(?<![\d.])\d{6,7}(?![\d])"),                        # grid digits
    re.compile(r"[°º˚]"),                                             # degrees
    # נ"צ standing alone: not נציג, not inside an abbreviation (תמנ"צ, טנ"צ).
    re.compile(r"(?<![א-ת])נ\s?[\"״'׳.]\s?צ(?![א-ת])|נקודת ציון|קואורדינט"),
    re.compile(r"\b[NS]\s?3[5-8]\b|\b3[5-8]\s?[NSR]\b|\bUTM\b|\bITM\b|\bMGRS\b", re.IGNORECASE),
    re.compile(r"(?<![\d.])\d{2}\.\d{2,}\D{1,8}\d{2}\.\d{2,}(?![\d])"),  # decimal degrees
)
_MARKER_REACH = 40


def escalations(content: str, found: List[Coordinate]) -> List[Escalation]:
    spans = _spans(content, found)
    reasons = []
    for pattern in _HINTS:
        for match in pattern.finditer(content):
            if not _explained(match.span(), spans):
                reasons.append(Escalation("coordinate_hint", _context(content, match.span())))
    reasons += [Escalation("ambiguous_coordinate", c.raw) for c in found
                if any(w.startswith("ambiguous") for w in c.warnings)]
    return _unique(reasons)


def _spans(content: str, found: List[Coordinate]) -> List[Tuple[int, int]]:
    spans = []
    for coordinate in found:
        start = content.find(coordinate.raw)
        while start >= 0:
            spans.append((start, start + len(coordinate.raw)))
            start = content.find(coordinate.raw, start + 1)
    return spans


def _explained(span: Tuple[int, int], spans: List[Tuple[int, int]]) -> bool:
    start, end = span
    for found_start, found_end in spans:
        if found_start <= start and end <= found_end:
            return True
        if end <= found_start <= end + _MARKER_REACH:  # a marker right before a coordinate
            return True
    return False


def _context(content: str, span: Tuple[int, int]) -> str:
    start, end = span
    return content[max(0, start - 8):min(len(content), end + 8)].strip()


def _unique(reasons: List[Escalation]) -> List[Escalation]:
    seen, unique = set(), []
    for reason in reasons:
        if reason not in seen:
            seen.add(reason)
            unique.append(reason)
    return unique
