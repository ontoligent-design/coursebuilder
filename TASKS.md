# Tasks

**How this file works**

- One task per `###` heading, followed by the requirements in plain text, as long
  as they need to be. Write a new task as just `### Short title`, with no ID:
  Claude adds one (`### T007 · Short title`) the next time it reads the file.
- Add a `Repo:` line if the work isn't in this repo.
- The section a task is in is its status: **Open** (to do), **Later** (parked),
  **Closed** (done or dropped).
- Ideas that aren't decided work belong in `docs/ideas/` (one file per idea),
  not here. When you decide to act on one, its tasks come here and link back to it.
- IDs go up by one and are never reused. Claude assigns them and fixes duplicates.
- Commits for a task start their message with its ID (`T007: …`), so
  `git log --grep=T007` finds them.
- To close a task, move it to **Closed** and add one line: `Done 2026-12-11` or
  `Dropped 2026-12-11: reason`. Make that move in the same commit as the work.
- Claude reads this file at the start of a session and works tasks when asked. It
  numbers tasks that have no ID, adds notes under a task as `Note (Claude): …`,
  and creates new tasks only when asked.

## Open

### T001 · Explain the empty grid when cb.html is opened as a file

Opening `cb.html` directly (`file://`) with no saved state in the browser silently
shows the empty starting grid, which looks like data loss. Show a notice instead:
"No saved schedule in this browser. Run `cb serve` and open http://localhost:8765."
Don't show it in server mode, or in file mode when saved state exists.

## Later

(none)

## Closed

Work before 2026-12-10, when this file was started, is in `git log`.

### T003 · Commit DS 5001 working state

Repo: ~/Repos/Courses/DS5001/DS5001-2027-01/cb-repo

`cb-state.json` has 32 more cards than the last commit (238 vs. 206). Commit it.

Note (Claude): Committed and pushed in cb-repo as e0f3ed7 "Move more cards out
of library" (2026-12-11), with 246 cards.

Done 2026-12-11

### T002 · Connecting GitHub must not push an empty schedule

In file mode, saving a GitHub token immediately pushes the open state to
`cb-state.json` in the course's GitHub repo, even when that state is the empty
starting grid. Connecting must never overwrite a non-empty schedule on GitHub with
an empty one. One possible approach: load from GitHub when connecting, and push only
after that.

Done 2026-12-11

### T006 · Move the Canvas token out of the repo and rotate it

The Canvas token was in `.canvas` in the repo root and in `CANVAS.md`, neither of
which was gitignored. It now lives in `~/.canvas`, outside any repo. The old token
was deleted in Canvas, and the new one ("Course Builder") expires 2027-03-09.
No commit was involved.

Done 2026-12-09

### T004 · Review and commit pending coursebuilder changes

Uncommitted as of 2026-12-10:

- modified: `cb/cli.py`, `cb/migrate.py`, `cb/templates/course_builder.html.j2`,
  `CLAUDE.md`
- new: `CANVAS.md` (token removed 2026-12-09), `docs/canvas-integration.md`,
  `TASKS.md`

Review, then commit, splitting into separate commits where the changes are
unrelated.

Note (Claude): Mostly done in 979f8f3 "Added Canvas integration spec"
(2026-12-10), which has no token in it. Still uncommitted: `TASKS.md` and the
`CLAUDE.md` pointer to it. Committing those as `T004: …` closes this task.

Done 2026-12-10

### T005 · Canvas front-end

Use cb's schedule as a front-end to Canvas. Tabled 2026-12-10 to focus on the
current app.

Dropped 2026-12-10: an idea, not a task. Moved to
`docs/ideas/canvas-front-end.md`.
