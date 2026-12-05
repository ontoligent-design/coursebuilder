# coursebuilder

## Purpose

`cb` is a Python CLI that generates self-contained single-page HTML course builder
apps from a YAML configuration file. One YAML config produces one HTML file per
course instance (one semester offering).

**Two-tier architecture:**
- **Tier 1 (source layer):** YAML config + optional CSV of cards + optional prior
  course JSON. Human-editable, version-controllable.
- **Tier 2 (generated artifact):** A self-contained `.html` file with no external
  dependencies. The runtime app for that course instance.

## Package Structure

```
cb/
  cli.py          # Click entry point; cb init command and helpers
  calendar.py     # WEEKS array generation from YAML schedule config
  migrate.py      # Card extraction and remap logic from prior course JSON (stubbed)
  render.py       # Jinja2 template rendering (implemented)
  templates/
    course_builder.html.j2   # Full app with Jinja2 injection points
```

**What's implemented:** `calendar.py` (fully), `render.py` (fully), `cli.py`
(`init` command, `_validate_config`, `_empty_state`, `_import_csv`).

**What's stubbed:** `migrate.py` (`extract_state`, `_meeting_days_from_state`).

## Key Design Decisions

**No silent overwrites.** `cb init` fails if the output file already exists.
Use `--force` to override. This is intentional — the generated HTML is
write-once from `cb`'s perspective.

**localStorage keyed by course ID.** The storage key is `cb-{course.id}-v1`.
On first open, the app seeds from the injected initial state and saves to
localStorage. On subsequent opens, localStorage wins. If the user deletes the
HTML and regenerates it, the old localStorage entry is recovered — this is
desirable fault-tolerance, not a bug.

**Migration remaps only when meeting patterns match.** When `--from prior.json`
is supplied, cell assignments are remapped by week/day key (w01-mon → w01-mon)
only if the prior course and new course have identical `meeting_days`. Otherwise
all cards go to the palette. `--no-remap` forces palette-only regardless.

**`autoescape=False` in Jinja2.** Intentional — JSON blobs are injected directly
into `<script>` tags. HTML escaping would corrupt the JSON.

**YAML validation is strict.** `cb init` fails fast with specific, actionable
error messages rather than producing a silently broken HTML file.

## The Prototype

`~/Repos/Courses/DS5001/DS5001-2027-01/course-builder.html` is the reference
implementation the template was adapted from. When in doubt about intended UI
behavior, check there.

## Development Workflow

Install in editable mode:
```bash
pip install -e .
```

Test in a directory outside the repo:
```bash
mkdir ~/tmp/cb-test && cd ~/tmp/cb-test
cb init -f path/to/config.yaml
```

## Broader Vision

`cb` is currently a single-user preprocessing tool. The longer-term goal is a
schedule-first LMS with three cleanly separated concerns:

1. **Course materials** — textbook, notebooks, slides; built with tools like
   Jupyter Book; the LMS links to them via card URLs.
2. **LMS** — organized aggressively around the schedule matrix; this is what
   `cb` is the seed of.
3. **Learning object repository** — reusable, versioned assessments with their
   own lifecycle, independent of any course instance.

The card model (type, module, description, URL) is designed to survive this
transition. The key unresolved architectural question is whether a card in a
schedule is a *copy* of a learning object or a *reference* to a versioned one.
