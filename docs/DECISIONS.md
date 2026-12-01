# Decisions

Why the service is the way it is. Each entry: the decision, then the reason.
Reference one as `R1`, `R2`… in code comments and commits.

## R1 — The model reads; code decides

The model is used for language: resolving Hebrew time expressions and
noticing coordinates in unusual layouts. It never converts a coordinate and
is never trusted on its own. A coordinate is kept only if its digits are in
the report; a time only if it parses and falls near `insert_time`.

*Why:* a hallucinated coordinate written to `geo` is a point on a map that
looks exactly like a real one. A wrong time is a wrong record. Both are
cheap to check in code, so code checks them.

## R2 — Coordinates are scanned without the model too

`coordinates.find_coordinates(content)` runs on every report, and the
model's list is added to it, not used instead of it.

*Why:* a model that misses a coordinate loses a location silently. The
regex costs nothing and finds the common shapes every time.

## R3 — The grid is decided by the digits

6/7 digits is full UTM 36N; 6/6 with an easting of 550k–850k is UTM 36N with
the northing's leading `3` dropped; 6/6 with an easting of 100k–300k is ITM.

*Why:* the reports' `714103/594828` was first assumed to be ITM. Read as
ITM it lands in Iraq; read as shortened UTM it lands at Jenin, which is the
place the report names. The two eastings' ranges do not overlap, so the
digits settle it without asking anyone.

**Amended by R17:** with Egypt to Syria in scope the ranges overlap, so the
digits alone no longer decide; R17 says what does.

## R4 — Both orders are tried; the region decides

Each pair is read easting-first and northing-first, and only readings
inside the region count. If both fit, the written order wins, with a
warning.

*Why:* reporters do not always write easting first, and the region check
is what makes a swapped pair unambiguous in practice.

## R5 — `insert_time` is the anchor and the fallback

Relative times are resolved against `insert_time`, in `Asia/Jerusalem`.
With no usable time in the report, `event_time = insert_time`, marked
`source: "insert_time"`.

*Why:* a report is written right after the event, so `insert_time` is the
best estimate available, and marking it keeps it distinguishable from a
time actually read from the text.

## R6 — Several coordinates are a MULTIPOINT

*Why:* "2 נ.צ אופציונליים" means the event is at one of them, and dropping
either loses information. The column is `geometry(Geometry,4326)`, so a
MULTIPOINT fits without a schema change.

## R7 — Place names without coordinates stay text

`geo` stays NULL; `location_text` carries the words.

*Why:* without a gazetteer, any coordinate for "סמוך לחוות גלעד" would be
invented. The text is kept so geocoding can be added later from the
`extraction` column.

## R8 — The table gains `id`, `extracted_at`, `extraction`

*Why:* `id` — the table had no key, and a write-back needs one (`ctid`
moves on update). `extracted_at` — a report with nothing in it would
otherwise be re-sent to the model on every batch forever. `extraction` —
the full result next to the row, queryable with SQL.

## R9 — Fill, don't overwrite; never clear

`event_time` and `geo` are written only where NULL unless `overwrite`; no
coordinates never clears `geo`.

*Why:* the table may hold values entered by people or other systems. A
batch should add information, never destroy it by default.

## R10 — A failed row is not written

*Why:* writing `extracted_at` on a failure would mark it done and it would
never be retried. One failure is reported and skipped; the batch goes on.

## R11 — Same stack and client as PakashAgent

psycopg 3 + pool, the OpenAI SDK against an OpenAI-compatible server, the
degradation ladder, `OPENAI_API_KEY` unprefixed, JDBC URLs accepted, TLS
to the model unverified.

*Why:* one way to connect to Postgres and to the model across the team's
services; the ladder already handles every quirk of the deployment's model
servers.

## R12 — A FastAPI service

*Why:* the user's choice. Free text, one row and a batch are all routes,
so the same core serves a UI, a script or a scheduler.

## R13 — The model explains itself first

The reply's first field is `reasoning`: 2–4 Hebrew sentences on which words
gave the time and the place. It is stored with the result.

*Why:* a model that writes its reasoning before its answer answers better,
and a person checking a doubtful row can see what the model thought without
re-running it.

## R14 — The trace is for people, and never stored

`POST /extract` with `trace: true` returns the prompt, the model call and
every decision step. `/reports/{id}/extract` and `/batch` do not, and
nothing of it is written to the table.

*Why:* the trace is several kilobytes per report, including the whole
prompt; stored for every row, it would dwarf the data. It exists to
understand one report, which is the UI's job.

## R15 — The UI is PakashAgent's stack, one page

Next.js + React + TypeScript + plain CSS with PakashAgent's tokens; `/api/*`
proxied to the service. One page, no router, no state library, no external
fonts.

*Why:* the user's choice, and one stack across the team's tools. Simple
because it does one thing: one report in, its extraction and reasoning out.
No external fonts or CDNs, so it works on a closed network.

## R16 — The model reads the notation; code does the arithmetic

The model returns each coordinate's parts (exact text, system, written
zone, which digits are easting/northing or lat/lon), never a converted
result. Code keeps it only if the text is in the report and every digit
used is in that text, converts it with pyproj, and tries the model's
reading first and every other reading after it.

*Why:* notations keep arriving (`N36 …`, `36N …E …N`, `X=… Y=…`, DMS,
Hebrew hemisphere words), and a prompt absorbs a new one with an example,
where a regex per notation grows without end. But a model doing the
arithmetic, or "completing" a shortened northing, would put wrong points
on a map that look exactly like right ones. Splitting text is what models
are good at; converting is what code is good at. The regex scan stays as
the safety net (R2).

## R17 — Reports come from six places; the core wins ties

Areas: the core (Israel, Judea and Samaria, Gaza) and the neighbours
(Lebanon, Syria, Jordan, Egypt), one box per country. A reading the
report states (a written zone, a named grid) wins if it lands in any area;
otherwise a core reading wins, then the written order, then UTM before
ITM. Any other in-area reading is named in a warning.

*Why:* the user's reports come from all six. One box around all of them
would include the eastern Mediterranean, where swapped pairs land. Most
reports are from the core, so a tie goes there, but a zone the report
writes (`37N`) is the report's own statement and beats a guess. The
warning keeps a genuinely ambiguous pair visible instead of silently
resolved.

## R18 — Rules first; the model only when they cannot settle a report

Every report goes through `app/bl/rules/` first, which calls no model. It
settles a report with no time words (`insert_time`) or exactly one clock,
and the coordinates the regex scan reads. It escalates, recording why in
`escalated_because`, on a relative or part-of-day time, a date, a weekday,
a clock in words, several clocks, coordinate-like text the scan did not
read, or an ambiguous coordinate. The model then runs with the full prompt
and every existing check. `mode` (`auto` / `rules` / `model`) chooses per
request; `rules` never calls the model and does not write a report that
needs it. On the rules path `location_text` is null.

*Why:* the user asked to try cheaper means first. On 4,370 real reports,
88% have no time words at all and most of the rest one clock: 97.5% need no
model. Escalating on doubt rather than guessing keeps the quality of the
model path where it matters: a relative time, several clocks or an
unread notation is exactly what the rules would get wrong. The vocabulary
leans wide on purpose — a false alarm costs one model call, a miss writes
`insert_time` silently. A report that needs the model and does not get it is
not written (as R10), so no provisional value enters the table. The place
name in words is the one thing given up without the model; it was the
user's choice to leave it empty rather than guess it with rules.

## R19 — A stated date with one clock is settled by the rules

The rules settle a report with exactly one stated date and exactly one
clock, and no other time words: the event is that clock on that date
(`source: "text_clock"`, precision `minute`). A stated date is a d/m date
with a year (`21/9/23`, `01.10.23`, `6.10.2023`) or one right after the
word תאריך (`תאריך זיהוי - 6/10`); with no year it is the anchor's year,
or the year before if that would be after the anchor. The value must lie
in the window around the anchor (14 days before, 24 hours after), or the
report escalates. Two dates, a date with no clock, a date with another time
word, or a bare `6/10` with neither year nor label still escalate.

*Why:* a WhatsApp export of form reports (`תאריך זיהוי` / `שעה` / `איפה
זיהה (ק.ד)`) sent every report to the model only because of the date
field, though the date and clock are both explicit: nothing is relative,
nothing to choose. Without the date the rules would also be wrong for a
report sent the next day (sent 29/09 about 28/9). A bare `6/10` can be a
fraction or a score, so only a year or the label makes it a date. On that
export the rules now settle 39 of 42 messages, and the three left are
genuinely relative (`היום`, `אתמול`).
