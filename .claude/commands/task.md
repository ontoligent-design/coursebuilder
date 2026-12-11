---
description: List open tasks in TASKS.md, or add a new one
argument-hint: "[new task, in your own words]"
---

Work with the task list in `TASKS.md` at the root of this repo. Its conventions
are at the top of the file.

Arguments: $ARGUMENTS

**If the arguments are empty: list.** Read `TASKS.md`. Show the tasks under
**Open**, one line each: ID, title, and the `Repo:` value if there is one. Then
say how many tasks are under **Later**. If any task under Open or Later has no ID,
first give it the next unused ID (count Closed tasks too, since IDs are never
reused) and say which ones you numbered. Change nothing else, and don't start
work on any task.

**If there are arguments: add.** Add one task at the end of **Open** with the
next unused ID. Write a short title, and turn the arguments into plain-text
requirements, keeping the user's wording where it's clear and not inventing
requirements. If it reads as an exploratory idea rather than decided work, don't
add it: suggest a file in `docs/ideas/` instead. Show the task as added. Don't
commit.
