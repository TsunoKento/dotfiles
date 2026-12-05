---
name: plan-checklist
description: >-
  Plan a task as a step-by-step checklist file kept outside the project
  (~/.claude/checklists/<project>/), get the user's OK, then work through it one
  step at a time, ticking off each step in the file as soon as it is done.
  Checklists persist across sessions, so this also resumes unfinished work.
  Use when the user asks to plan, break down, or track a task — e.g.
  「計画して」「やることリストを作って」「タスクを分解して」「チェックリストで進めて」
  「進捗を管理しながら進めて」「前回の続きから」 — or types /plan-checklist.
  Do not use it on your own initiative for ordinary multi-step work the user
  has not asked to plan, or when another workflow skill (such as /implement)
  is already driving the task.
argument-hint: "<task description>"
---

# Plan Checklist

Break a task into small, verifiable steps, write them to a checklist file, get
the user's OK, then work through the steps one at a time, ticking each off in
the file the moment it is done.

The file lives outside the project, so it never shows up in `git status` or
gets committed by accident, and it survives across sessions: a later session
can pick up exactly where this one stopped. That is what the file is for. It is
the durable record of where the work stands, so keep it accurate at every
moment, not just at the end.

Respond in the language the user is using.

## 1. Locate the checklist directory

Checklists are grouped by project under `~/.claude/checklists/`:

```bash
common=$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null) \
  && project=$(basename "$(dirname "$common")") \
  || project=$(basename "$PWD")
dir="$HOME/.claude/checklists/$project"
mkdir -p "$dir"
echo "$dir"
```

Using the git common dir means a worktree (e.g. `myapp-issue-12`) files its
checklists under the main repository's name (`myapp`), so they stay together
after the worktree is removed. Outside a git repository, the current
directory's name is used.

## 2. Look for an unfinished checklist

List the checklists in that directory that still have unchecked steps:

```bash
grep -l '^- \[ \]' "$dir"/checklist-*.md 2>/dev/null
```

- If the user asks to continue earlier work ("続きから", "resume"), or one of
  them is clearly the same task as the request, read it and resume it (go to
  step 5). Do not create a duplicate.
- If it is unclear whether the request matches an existing one, ask.
- Otherwise leave them alone and plan a new checklist.

## 3. Understand the task and break it down

**Task from the user:** $ARGUMENTS

If no task was given, ask the user what they want to do.

If the goal is ambiguous in a way that would change the plan, ask before
planning. Otherwise infer the most useful interpretation and record your
assumptions in Notes.

Read enough of the codebase to plan concretely. A plan that names the actual
files, functions, and commands is far more useful than a generic one. Follow
the project's conventions (CLAUDE.md, contributing docs) for workflow and for
test and lint commands.

**Check the size first.** If the task holds two or more features that could
each be released on their own, propose splitting it before planning — into
separate issues, if the project works issue by issue — and plan only the first
piece. A plan usually ends as one change for someone to review: with several
features in it, the change is too big to read, and feedback on the first
feature only arrives after all of them are built.

**Plan the commits.** When the work ends in commits, decide where they fall.
Group the steps into units that each leave the code working and can be read on
their own — for an issue, one acceptance criterion — and end each group with a
commit step. Order the steps unit by unit, taking each unit through every
layer it touches, rather than layer by layer: built layer by layer, nothing is
finished until the last layer is, so there is no point at which to commit.

**Plan the checkpoints.** Where the user should look at the work before it goes
on — because the project's workflow says so (e.g. reviewing spec changes before
implementing them) or because the user asked — add a checkpoint step: a step
whose description starts with `確認:` (`Check:` in English) and says what the
user checks. Keep them to points where the user's answer can change what comes
next; each one costs the user a round trip.

Good steps:

- are small enough to finish in one focused effort; split anything bigger
- are verifiable: it is obvious when the step is done (a test passes, a file
  exists, a command succeeds)
- are ordered so each one builds on finished ones
- include verification (tests, lint, build) where the project has it, either
  inside a step or as a step of its own

If the project has its own workflow (e.g. TDD), make each cycle a step: the
checklist drives the order, and the workflow governs how each step is done.

## 4. Write the checklist and get approval

Name the file `checklist-<task-name>.md`, where `<task-name>` is a short
kebab-case English slug (e.g. `checklist-add-csv-export.md`). If that name is
already taken by a different or finished checklist, append the date
(`checklist-add-csv-export-2026-12-03.md`).

Use this structure. Write the title, goal, steps, and notes in the user's
language; keep the headings as they are so later sessions can find their way
around the file.

```markdown
# Task: <descriptive title>

Created: <YYYY-MM-DD>
Project: <absolute path of the working directory>

## Goal

<one or two lines: what "done" looks like>

## Steps

- [ ] Step 1: <clear, actionable description>
- [ ] Step 2: <clear, actionable description>
- [ ] Step 3: <commit the unit, when the work ends in commits>
- [ ] Step 4: 確認: <what the user checks, at a checkpoint>

## Notes

<assumptions, decisions, blockers: add to this as you go>
```

Then show the plan and stop, for example:

```text
チェックリストを作成しました: <full path of the file>

1. <step 1>
2. <step 2>
3. <step 3>

この計画で進めてよいですか？ 修正があれば教えてください。
```

Wait for the user's OK before doing any of the work: the plan is cheap to change
now and expensive to change halfway. If the user asks for changes, update the
file and show the plan again. If the user has already said to go ahead without
waiting (e.g. 「計画したらそのまま進めて」), skip the wait.

## 5. Work through the steps

Take the steps in order, one at a time:

1. Do the step.
2. Verify it, using the project's test, lint, or build commands where they
   apply.
3. Mark it done in the file right away: `- [ ]` → `- [x]`. Do not save the
   updates for later. If the session ends unexpectedly, the file should still
   say exactly where things stand.
4. Add anything worth remembering to Notes: decisions, surprises, deviations
   from the plan.

At a checkpoint step (`確認:` / `Check:`), stop: show the user what to check —
a link, a diff, the screen to open — and wait. Tick it once the user is
satisfied; if they ask for changes, insert steps for them before going on.
Apart from blockers, checkpoints are the only places where work stops after
the plan is approved, unless the user said not to stop at them.

When resuming, read Notes first for the context left by the earlier session,
tell the user which step you are resuming from, and start at the first
unchecked step.

Plans change; keep the history honest rather than tidy:

- A step turns out to be unnecessary: do not delete it. Mark it
  `- [~] Skipped: <reason>`.
- New work turns up: insert a step where it belongs and note why in Notes.
- A blocker: record it in Notes, tell the user, and wait for direction instead
  of working around it silently.

## 6. Finish

When every step is `[x]` or `[~]`, append:

```markdown
## Summary

Completed: <YYYY-MM-DD>
<one or two lines: the outcome, and anything left for later>
```

Then report to the user: the outcome, the checklist's path, and any follow-ups.
Leave the file in place as the record of the work.
