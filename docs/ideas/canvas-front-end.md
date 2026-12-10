# Canvas Front-End

Status: tabled (2026-12-10) · First drafted 2026-12-09

## Goal

Use `cb`'s schedule-first model (a week × day matrix of cards) as a front-end to
Canvas. The schedule is planned in `cb`; Canvas stays the student-facing system of
record for submissions and grades.

## Access

### Credentials

A personal access token (Canvas → Account → Settings → **+ New Access Token**)
authenticates as the instructor, with all of the instructor's permissions.

- Token and base URL live in `~/.canvas`, outside any repository:

  ```bash
  CANVAS_TOKEN=...
  CANVAS_URL=https://canvas.its.virginia.edu
  ```

- The Canvas course ID is per-course, so it belongs in each course's
  `cb-config.yaml`, not in the credentials file:

  ```yaml
  canvas:
    course_id: 202450
  ```

- Give every token an expiry date. Generating a new token does **not** revoke the
  old one; delete the old one under *Approved Integrations*.

### API surfaces

| Surface | Use |
|---|---|
| REST (`/api/v1/...`) | Read and write courses, modules, assignments, Classic quizzes, pages, announcements, calendar events. `Authorization: Bearer <token>`. Paginated (max `per_page=100`; follow the `Link` header). Rate-limited (`X-Rate-Limit-Remaining`). |
| GraphQL (`/api/graphql`) | Mostly reads; useful for pulling a whole course in one request. |
| New Quizzes (`/api/quiz/v1/...`) | Separate, more limited API. Not needed yet: current courses use Classic quizzes. |

The `canvasapi` Python library (ucfopen) wraps REST and handles pagination.

### Constraints of a personal token

- **It always acts as the instructor.** Students cannot use a front-end that runs on
  the instructor's token.
- **Browsers can't call Canvas directly.** Cross-origin requests from a page are
  blocked, so live calls must go through a server.
- **No change notifications.** Webhooks/Live Events require an admin, so sync is
  on demand.
- **Dates are UTC.** `04:59:59Z` is 11:59:59 PM Eastern (EST); it shifts by an hour
  under EDT. `cb` must convert cell dates in `America/New_York`.

## Current state (survey, 2026-12-09)

| | DS 5001 (202450) | DS 2023 (180921) |
|---|---|---|
| Term / status | 2027 Spring, **unpublished** | 2026 Fall, **live** |
| Modules | 18 | 18 |
| Assignments / groups | 39 / 6 | 54 / 6 |
| Classic quizzes | 21 | 3 |
| Pages | 51 | 77 |
| Home view | wiki page | wiki page |

DS 5001's modules follow the `M01 …`–`M14 …` pattern, each holding SubHeaders,
external URLs, files, pages, one lab assignment and one or two quizzes.

**DS 5001's due dates are still from the previous offering** (e.g. "M01 Lab" due
2026-01-15). The shell was copied and the dates never moved. Recomputing them from a
schedule is the most immediate use for this integration.

## Model mapping

| cb | Canvas |
|---|---|
| Week/day cell | `due_at` / `unlock_at` on the item, or a calendar event |
| Card — lab, homework | Assignment (`submission_types`) |
| Card — quiz | Classic Quiz |
| Card — lecture, reading + URL | Module item: Page or ExternalUrl |
| cb module (`{id, label}`) | Canvas Module (optionally also an assignment group) |
| `weekNotes` / `cellNotes` | Module SubHeaders or page content |
| Published `docs/index.html` | Course front page |

### Cards as references

Each card gains an optional link to the Canvas object it represents:

```json
"c001": {
  "id": "c001",
  "title": "Text into Tidy Data",
  "type": "lab",
  "module": "m02",
  "canvas": { "kind": "assignment", "id": 1234567 }
}
```

This settles the open question in CLAUDE.md for the Canvas case: a card is a
**reference** to a Canvas object, not a copy. Cards without a `canvas` field are
`cb`-only.

## Proposed phases

### 1. `cb canvas pull` (read-only)

Import an existing Canvas course into the palette.

- Read modules (with items), assignments, quizzes and pages.
- Create one card per gradable item or linked resource, with `canvas.kind` and
  `canvas.id` set; map Canvas modules to `cb` modules by name.
- Leave cards in the palette; never place them in cells automatically.
- Re-running is idempotent: cards already linked by `canvas.id` are updated, not
  duplicated.

Writes nothing to Canvas, so there's no risk.

### 2. `cb canvas push --dry-run`, then `cb canvas push`

Write the schedule back to Canvas.

- For each placed card with a `canvas` link, compute the date from its cell (WEEKS
  array + a default time per card type, e.g. labs due 11:59 PM local).
- `--dry-run` prints a diff (`M01 Lab: due 2026-01-15 → 2027-01-21`) and changes
  nothing.
- Without `--dry-run`, apply only the changes in the diff.
- Safety:
  - Refuse to push to a **published** course without `--yes`.
  - Test against a sandbox course or a still-unpublished shell first. Students
    don't see changes to an unpublished course.
- Initial scope is dates only; titles, descriptions and module membership come later.

### 3. Live editing through `cb serve`

Add `/canvas/*` routes to the existing local server that forward requests to Canvas.
The browser app calls `localhost`; the token stays on the server. This gets around
the cross-origin restriction and allows "sync now" from the UI.

### 4. Student-facing (later)

A front-end that students use *inside* Canvas needs an **LTI 1.3** tool, registered
by the institution's Canvas admins (UVA ITS) with a developer key. Until then,
publish the static schedule and link or embed it from the course front page.

## Open questions

- `canvasapi` vs. plain `requests`: the library is convenient, but it adds a
  dependency to a tool that currently has few.
- How should module membership sync: should moving a card between `cb` modules move
  the Canvas module item?
- Default times per card type: where do they live (`cb-config.yaml`?)
- Calendar events for class meetings (DS 5001 has 88): generate them from the
  `schedule` config, or leave them alone?
- Should `pull` bring in SubHeaders and files as cards, or only gradable items and
  URLs?

## Reference

- Canvas API docs: https://developerdocs.instructure.com/services/canvas
- Token lookup tip: `GET /api/v1/users/self/tokens/<hint>`, where `<hint>` is the
  first five characters after the `~` in the token, returns the token's purpose,
  creation date and expiry.
