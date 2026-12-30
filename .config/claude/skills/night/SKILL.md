---
name: night
description: >
  Run labelled GitHub issues unattended overnight, one after another, and read
  the report in the morning. Use when the user wants issues worked on while they
  sleep or are away ("夜の間に進めて", "寝ている間に issue をやっておいて", "/night"),
  wants to choose which issues are fit for that, or asks what happened last
  night ("夜の結果は？", "朝の報告を見せて", "/night report"). Do not use it for
  working on one issue together with the user; that is /implement.
---

# Night Skill

`scripts/night_run.py` gives each labelled issue to a fresh `claude -p` session
in its own worktree, and writes a report as it goes. Merging is always left to
the user.

The script, not a Claude session, drives the loop: it still stops on time and
still leaves a report when the usage limit is reached.

| Label | How far it goes |
|---|---|
| `night-ok` | Implements, reviews and opens a PR. The label means the user has approved the spec as the issue, or its draft PR, states it |
| `night-draft` | Writes only the docs change and opens a draft PR, for the spec check in the morning |
| `night-idea` | Makes an HTML page of proposals, linked from the report. Changes nothing in the repository or on GitHub |

The script passes [worker.md](worker.md) to every session as its rules. Change
that file, not this one, when a report shows that the sessions should decide or
stop differently.

---

## Before the night: choose the issues

1. List the open issues and suggest a label for each, with a reason:
   - `night-ok`: the acceptance criteria (達成基準) are specific, and tests or
     a comparison with the code can tell whether they are met.
   - `night-draft`: what to build is clear, but how it should behave is not
     written down yet.
   - `night-idea`: the user has to choose by looking, such as names or a new
     design. What the page should show has to be in the issue.
   - No label: it needs a large decision that a page of proposals would not help
     with, or another unmerged PR first.
2. Add labels only after the user agrees: a label is their approval to work
   without them. Create a missing label with `gh label create`.
3. Show what would run:

   ```bash
   ~/.claude/skills/night/scripts/night_run.py --dry-run
   ```

4. Ask the user to start it themselves in a separate terminal, from the
   project's directory, so that it does not depend on this session:

   ```bash
   ~/.claude/skills/night/scripts/night_run.py
   ```

   Remind them to keep the Mac plugged in with the lid open, and Docker running
   if the project needs it.

Options: `--until HH:MM` (default 04:00), `--issue N` (only that issue; it still
needs a label), `--issue-minutes M` (limit for one issue, default 120), `--dry-run`.

## In the morning: read the report

Reports are in `~/.claude/night/{project}/{start time}/report.html`; `latest`
points to the newest. Open it for the user with `open`, and read it yourself.
Then check the current state of each PR (`gh pr view`, `gh pr checks`), which
the page does not follow, and tell the user, in this order:

1. What needs their decision
2. PRs ready for review, and drafts whose docs need checking
3. What did not finish, and why
4. Why the run ended

For a draft PR, once the user approves the docs, either continue in its worktree
with `/implement`, or replace the issue's `night-draft` label with `night-ok`: the
next night then implements it in the same branch and PR. The worktree has to be
clean and match the PR.

A `night-idea` issue is done once. To get new proposals, delete its
`issue-{N}` folder under the reports.

Otherwise, an issue that already has a branch, a worktree or an open PR is
skipped on later nights, so that a second session does not build on
half-finished work.
For unfinished work, either continue it in its worktree with `/implement`, or
remove the worktree and branch, after the user agrees, so that it starts afresh.
