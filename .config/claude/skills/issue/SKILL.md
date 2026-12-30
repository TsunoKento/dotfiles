---
name: issue
description: >
  Create a GitHub Issue and a corresponding worktree branch for issue-driven development,
  splitting a request that holds several features into a parent issue and sub-issues so
  each PR stays small. Also sets up the worktree for an issue that already exists, such as
  the next sub-issue ("/issue 42", "start issue 42").
  Use this skill whenever the user wants to start working on a new feature, bug fix,
  or task — even if they say "create an issue for X", "start working on X",
  "make a ticket for X", or "let's tackle X". This skill handles issue creation and
  worktree setup. Use /implement afterwards to implement the issue.
---

# Issue-Driven Development Skill

Create a GitHub Issue and set up an isolated worktree branch in one step.

One issue becomes one PR. Keep each issue small enough that its PR can be read
in one sitting: when a request holds several features, split it into a parent
issue and sub-issues, and work through the sub-issues one at a time.

## Branch Naming Convention

```
issue-{number}-{short-slug}
```

Slug is derived from the issue title: lowercase, spaces/special characters replaced
with hyphens, ~4 meaningful words (drop stop words like "in", "the", "a", "an",
"for", "of", "to"). For a title in another language, such as Japanese, use English
words for its meaning.

| Issue title | Branch |
|---|---|
| "Add web server setup" | `issue-1-web-server-setup` |
| "Fix auth bug in login" | `issue-42-fix-auth-bug` |
| "Add dark mode support" | `issue-7-add-dark-mode` |
| "習慣の編集機能の追加" | `issue-45-manage-habits` |

---

## Instructions

If `$ARGUMENTS` is only an issue number (`42` or `#42`), the issue already exists:
follow [Starting from an existing issue](#starting-from-an-existing-issue) instead.

### 1. Check the base branch

Confirm the current branch looks like an appropriate base (e.g., `main`, `master`,
`develop`). If already on a feature branch, ask the user whether to continue from there.

### 2. Collect issue details

- If `$ARGUMENTS` is provided, use it as the issue title. Otherwise ask for the title.
- Draft the issue body from the title using this template:

  ```
  ## 背景

  {inferred background / problem statement}

  ## 達成基準

  {inferred acceptance criteria, formatted as a markdown checklist}

  ## 注釈

  {inferred notes, or omit this section if nothing relevant}
  ```

- When the issue adds, changes or removes behavior that the project's docs
  describe or should describe, include a criterion for updating them. Search the
  docs for the behavior and name the files and sections found, so that a rule
  written in two places is not updated in only one. This matters most for
  removals and small changes, where the docs are easily forgotten. If no docs
  need to change, say why in 注釈 instead.

### 3. Check the size of the draft

Before showing the draft, check whether it should be one issue. A PR that
carries several features is hard to review even when each one is small: the
reviewer has to hold all of them in mind at once, and one late fix holds up
the rest.

Propose a split when the draft holds **two or more features that could each be
released on their own** — for example adding, renaming and deleting the same
thing. As a secondary signal, 10 or more acceptance criteria usually means this.
Criteria that only make sense together — a feature with its validation, error
messages and docs — are one feature: do not split them apart.

When proposing a split, show the plan with the draft:

```
この issue には単独でリリースできる機能が {n} 個入っているので、
親 issue と sub-issue に分けることを提案します。

親: {parent title}
  1. {sub-issue title}（達成基準 {k} 個）
  2. {sub-issue title}（達成基準 {k} 個）
  ...
```

Order the sub-issues so that each one, once merged, leaves the app working on
its own, and later ones build on earlier ones (e.g. rename → add → delete).
Docs changes go in the sub-issue whose behavior they describe.

- Show the draft (or the split plan with each sub-issue's draft) and ask: "Does
  this look good, or would you like to change anything?" Iterate until the user
  is satisfied. The user may keep it as one issue.
- When split, also draft the parent body:

  ```
  ## 背景

  {why, and what the user can do once every sub-issue is done}

  ## 注釈

  {why it is split this way and in this order; decisions shared by the sub-issues}
  ```

  The parent has no 達成基準: GitHub lists its sub-issues and their progress.
- In the same message as the draft, ask for labels (optional, comma-separated),
  so the user can answer both at once.

### 4. Create the GitHub issue

```bash
gh issue create --title "..." --body "..." [--label "..."]
```

Parse the issue number from the URL in the output (e.g., `.../issues/42` → `42`).

When split, create the parent first, then each sub-issue in order, then link
each sub-issue to the parent in the same order. `gh` has no flag for this, and
the REST API takes the sub-issue's id, not its number. Keep `{owner}` and
`{repo}` as written: `gh api` fills them in from the current repository.

```bash
SUB_ID=$(gh api "repos/{owner}/{repo}/issues/{sub-issue number}" --jq .id)
gh api "repos/{owner}/{repo}/issues/{parent number}/sub_issues" -F sub_issue_id="$SUB_ID"
```

Confirm the links with:

```bash
gh api "repos/{owner}/{repo}/issues/{parent number}/sub_issues" --jq '.[] | "#\(.number) \(.title)"'
```

From here on, `{number}` is the first sub-issue: only it gets a worktree now.
The next one starts after its PR is merged, so that it branches from a main
that already has the earlier changes.

> If `gh` is not authenticated, surface the error and suggest `gh auth login`.
> If no git remote exists, explain that a remote is required.

### 5. Create a worktree for the new branch

Working in an isolated worktree keeps the main branch clean and lets you run the
dev server on a separate port without conflicts.

```bash
REPO_NAME=$(basename "$(git rev-parse --show-toplevel)")
git worktree add "../${REPO_NAME}-issue-{number}" -b issue-{number}-{slug}
```

If CLAUDE.md documents an `APP_PORT` convention, create a `.env` file so the
dev server uses a non-conflicting port. Pick the lowest port from 8000 upward that
is neither listening on this machine nor already assigned to another worktree
(a worktree without `.env` falls back to the default `8080`):

```bash
if grep -q "APP_PORT" CLAUDE.md 2>/dev/null; then
  USED=$(git worktree list --porcelain | sed -n 's/^worktree //p' | while read -r wt; do
    if [ -f "$wt/.env" ]; then sed -n 's/^APP_PORT=//p' "$wt/.env"; else echo 8080; fi
  done)
  PORT=8000
  while echo "$USED" | grep -qx "$PORT" || lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; do
    PORT=$((PORT + 1))
  done
  echo "APP_PORT=${PORT}" > "../${REPO_NAME}-issue-{number}/.env"
fi
```

Confirm success with `git worktree list`.

> If branch creation fails (e.g., already exists), report the error and suggest
> a corrected branch name.

### 6. Switch the session into the worktree

So the user does not have to `cd` or restart Claude, move this session into the
new worktree with the `EnterWorktree` tool, passing the worktree's absolute path:

```bash
realpath "../${REPO_NAME}-issue-{number}"
```

Call `EnterWorktree` with `path` set to that absolute path, then confirm with
`pwd` and `git branch --show-current` that the session is now on
`issue-{number}-{slug}`.

> If `EnterWorktree` is unavailable or refuses (e.g., the session is already in
> another worktree), report it and tell the user to start Claude in the worktree
> directory instead.

### 7. Report to the user

Show the issue URL, new branch name, worktree path, and APP_PORT (if created).
When split, also show the parent URL and every sub-issue's number and title, and
say that the next sub-issue starts with `/issue {next number}` once the current
PR is merged.

Then suggest: "Ready to implement? Run `/implement {number}`."

---

## Starting from an existing issue

When `$ARGUMENTS` is only an issue number, the issue already exists — usually
the next sub-issue of a parent. Do not create or edit any issue; set up its
worktree.

1. Check the base branch as in step 1. The new branch starts from it, so if it
   is behind its remote, pull first (`git pull --ff-only`): the previous
   sub-issue's merged changes must be in the new branch.
2. Read the issue and its open sub-issues:

   ```bash
   gh issue view {number} --json title,state --jq '.title, .state'
   gh api "repos/{owner}/{repo}/issues/{number}/sub_issues" --jq '.[] | select(.state == "open") | "#\(.number) \(.title)"'
   ```

   - Closed: tell the user and stop.
   - It has open sub-issues: it is a parent, and the work happens in its
     sub-issues. Show them and ask which one to start (suggest the first),
     then go on with that sub-issue's number.
3. If `git worktree list` already shows a worktree on `issue-{number}-*`, switch
   into it (step 6) instead of creating another.
4. Otherwise derive the slug from the issue title and continue with steps 5–7.

---

## Arguments

`$ARGUMENTS` — Optional. An issue number, to set up the worktree for that
existing issue; otherwise the title of a new issue, or context to understand
what issue to create.
