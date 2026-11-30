# UI (`ui/`)

One page: paste a report, see its extraction and how it was reached. It
calls `POST /extract` with `trace: true` and the chosen `mode` (auto /
rules / model), and **never writes to the table**. A result from the rules
path has no `model` in its trace: every model-only section must render
without it.

Next.js App Router, React 18, TypeScript, plain CSS: PakashAgent's
`frontend/` stack, deliberately smaller (one page, no router, no state
library, no markdown, no external fonts).

```bash
npm install
npm run dev          # :3000; /api/* → BACKEND_URL (default http://127.0.0.1:8000)
npm test             # node --test on src/lib (Node 22+ strips the types)
npm run typecheck && npm run lint && npm run build
```

| Path | Owns |
|---|---|
| `src/app/page.tsx` | The page's one state: idle / busy / done / error; cancelling a call |
| `src/app/layout.tsx` | `<html lang="he" dir="rtl">`, the theme set before paint |
| `src/services/api.ts` | `request()` and the two calls; Hebrew error text from `{detail}` |
| `src/types.ts` | The service's contracts, mirrored from `app/contracts.py` |
| `src/lib/whatsapp.ts` | Reading a pasted WhatsApp export line: insert time, sender, content |
| `src/lib/highlight.ts` | Splitting the report into marked and plain pieces |
| `src/lib/labels.ts` | Hebrew for every code (grid, area, source, precision, rung, mode, escalation reason), date format |
| `src/lib/samples.ts` | The "דוגמה" reports |
| `src/components/` | `ReportForm` (with `ModePicker`), `ResultView` → `MethodBanner`, `TimeCard`, `PlaceCard`, `MarkedReport`, `Thinking` → `CoordinateSteps`; `Header`, `Waiting`, `EmptyState`, `CopyButton` |
| `src/hooks/` | `useTheme` (as PakashAgent's), `useHealth` (`/health` every 30 s) |
| `src/styles/tokens.css` | PakashAgent's tokens, trimmed; the one form-field rule |
| `src/styles/app.css` | Everything else |

## Rules

- **Logic lives in `src/lib/`, pure and tested**; components render. A
  new rule about the data (parsing, matching, formatting) goes in `lib/`
  with a test in `tests/`. `lib/` files import nothing, so Node can run
  them directly.
- **`src/types.ts` follows `app/contracts.py`.** Change both together.
- **Every code the service returns is shown in Hebrew through
  `lib/labels.ts`**, with the raw code as a fallback, never a blank.
- **Times are wall-clock text.** `formatLocal` reads `YYYY-MM-DDTHH:MM`
  as written; never pass a service time through `new Date(iso)` for display,
  which would shift it by the browser's zone.
- **Nothing external at runtime**: no CDN, no web fonts, no map tiles. The
  deployment may be a closed network.
- **The trace's step texts are shown, not parsed**, apart from the leading
  ✓ / ✗ / ← (`stepTone`).
- **RTL first.** Logical properties (`inset-inline-start`,
  `padding-inline-start`, `margin-inline-start`), `dir="ltr"` only on
  coordinates, WKT, JSON and the anchor line. A coordinate inside Hebrew text
  is isolated (`unicode-bidi: isolate`) or `33°16'48"N` gets reordered. Check light, dark and a 390px
  phone: no horizontal page scroll.
- Tokens from `tokens.css`; colour carries meaning only (blue = action or
  time, teal = coordinates, violet = place, green / red / amber = kept /
  dropped / fallback).
- Controls at least 44px, visible focus, motion off under
  `prefers-reduced-motion`.
