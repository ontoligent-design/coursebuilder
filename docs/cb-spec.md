# `cb` — Course Builder CLI Spec (Original Design Document)

> **Note:** This is the original design spec written before implementation.
> It is preserved for reference but is out of date. See `README.md` for
> current usage, commands, and file conventions.

## Overview

`cb` is a Python command-line tool that generates self-contained single-page HTML
course builder apps from a YAML configuration file. Each generated HTML file is a
fully functional drag-and-drop course planning tool for one course instance (one
semester offering). The tool also supports migrating content from a prior course
instance into a new schedule.

---

## Installation

Installed as a Python package with a console script entry point:

```bash
pip install -e .
```

After installation, `cb` is available as a system command:

```bash
cb init -f ds5001-2027-08.yaml
```

### Dependencies

- `click` — CLI interface
- `PyYAML` — YAML config parsing
- `Jinja2` — HTML template rendering

---

## Commands

### `cb init`

Generate a new course builder HTML file from a YAML config.

```bash
cb init -f <config.yaml> [options]
```

**Options:**

| Flag | Description |
|------|-------------|
| `-f, --file <path>` | Path to course YAML config (required) |
| `--cards <path.csv>` | Pre-populate the card palette from a CSV file |
| `--from <prior.json>` | Migrate card library from a prior course's exported JSON |
| `--no-remap` | When migrating, place all cards in palette (skip remap attempt) |
| `--force` | Overwrite output file if it already exists |
| `-o, --output <filename>` | Override output filename (default: `{course.id}.html`) |

**Behavior:**

- Fails with a clear error if the output file already exists and `--force` is not set
- Fails fast on any YAML validation error with a specific, actionable message
- Warns (but does not fail) on recoverable issues such as skipped CSV rows or
  migration pattern mismatch

---

## YAML Schema

```yaml
course:
  id: DS5001-2027-08         # used for output filename and localStorage key
  title: "Text as Data"
  code: "DS 5001"
  semester: "Fall 2027"

schedule:
  meeting_days: [mon, wed, fri]   # valid values: mon tue wed thu fri
  start_date: 2027-08-25          # ISO 8601
  end_date: 2027-12-05
  recesses:
    - start: 2027-11-24
      end:   2027-11-28
      label: "Thanksgiving Recess"
  holidays:
    - date:  2027-09-01
      label: "Labor Day"

output:
  filename: ds5001-2027-08.html   # optional; defaults to {course.id}.html
```

### Validation Rules (strict — fail fast)

- `course.id` is required and must be a valid filename stem (no spaces or special characters)
- `schedule.start_date` must be before `schedule.end_date`
- `schedule.meeting_days` must contain at least one valid day name; unknown values
  produce a specific error (e.g., `"tue" is not a valid day — did you mean "thu"?`)
- Recess `start` must be before recess `end`
- Recess and holiday dates must fall within the semester range
- Overlapping recesses are an error

---

## Calendar Generation

`calendar.py` computes the `WEEKS` array from the YAML config at generation time.
The result is baked into the generated HTML — no calendar logic runs in the browser.

**Rules:**

- One row per calendar week from the week containing `start_date` through the week
  containing `end_date`
- Columns are the configured `meeting_days`; non-meeting days are not shown
- Partial first/last weeks produce `no-class` cells for missing days (rectangular
  matrix, same as current app)
- A holiday on a meeting day produces a `no-class` cell for that day only
- A recess week produces a single spanning row ("Spring Recess — No Classes"),
  same as current app
- Week labels are derived from the first and last meeting dates of that week
  (e.g., `Aug 25–27`, `Nov 29–Dec 3`); the month is shown on the second date
  only when it differs from the first

---

## Migration (`--from prior.json`)

When a prior course JSON is supplied, `migrate.py` extracts the card library and
optionally remaps cell assignments to the new schedule.

**Remap eligibility:**
Remap is attempted only when the prior course and the new course have identical
`meeting_days`. If they differ, all cards are placed in the palette and the user
is informed explicitly:

```
Meeting days don't match (MWF → TTh). All cards placed in palette.
Use --no-remap to suppress this warning.
```

**Remap behavior (when eligible):**
- Cell assignments are carried over by week/day key (e.g., `w01-mon → w01-mon`)
- Assignments that exceed the new schedule's week count fall to the palette
- `--no-remap` forces all cards to palette regardless of pattern match

**Card IDs:**
Each generated HTML is its own ID space. Card IDs are regenerated from scratch
on migration; there is no cross-course card identity.

---

## State & Persistence

The generated HTML uses `localStorage` for persistence, keyed by `course.id`
(e.g., `cb-ds5001-2027-08-v1`).

**On first open:** `localStorage` is empty; the injected initial state (cards,
container assignments) seeds the app and is immediately saved to `localStorage`.

**On subsequent opens:** `localStorage` wins; injected state is ignored.

**Edge case — file regenerated with `--force`:** If the user regenerates the HTML
after deleting the file, the old `localStorage` entry for that course ID is still
present in the browser. The user will see their prior work rather than the new
injected state. This is intentional — erring on the side of fault tolerance.

---

## Output

A single self-contained `.html` file with no external dependencies. The file is
the current course builder app with the following values injected via Jinja2:

- Course metadata (title, code, semester) → header display
- `WEEKS` array → schedule matrix
- `MODULES` list → palette module chips and selects
- Initial card and container data → `if (!loadState())` block
- `localStorage` key → derived from `course.id`

---

## Package Structure

```
cb/
  __init__.py
  cli.py            # click entry point; defines `cb init` and its options
  calendar.py       # WEEKS array generation from YAML schedule config
  migrate.py        # card extraction and remap logic from prior course JSON
  render.py         # Jinja2 template rendering
  templates/
    course_builder.html.j2   # current app with Jinja2 placeholders
pyproject.toml
```

---

## Error & Warning Messages

| Situation | Behavior |
|-----------|----------|
| Output file already exists | Error — instructs user to use `--force` or a new directory |
| Invalid YAML field | Error — names the field and explains the constraint |
| Unknown meeting day | Error — suggests the likely correct value |
| `start_date` after `end_date` | Error |
| Recess outside semester range | Error |
| Migration: pattern mismatch | Warning — all cards to palette |
| Migration: cells beyond new schedule length | Warning — excess cards to palette |
| CSV: malformed or missing required fields | Warning — names the skipped rows |
| CSV: duplicate cards (by URL or title) | Warning — count of skipped duplicates |
