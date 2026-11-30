"""Why a report goes to the model: one reason, with the words that caused it."""

from dataclasses import asdict, dataclass

# relative_time       a time the rules do not resolve: "אמש", "לפני כשעה", "23.01", "ביום שני"
# several_clocks      more than one distinct clock: which is the event is a judgement
# coordinate_hint     something coordinate-like the scan did not explain: digits, °, נ"צ, N36
# ambiguous_coordinate a coordinate the scan read, but with another reading in an area
# forced              mode=model was asked for
CODES = ("relative_time", "several_clocks", "coordinate_hint", "ambiguous_coordinate", "forced")


@dataclass(frozen=True)
class Escalation:
    code: str
    evidence: str

    def as_dict(self) -> dict:
        return asdict(self)
