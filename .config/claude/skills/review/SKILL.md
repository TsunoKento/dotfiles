---
name: review
description: >
  Review implemented code for a GitHub Issue: run /code-review and fix findings,
  run /simplify, check the docs against the changed behavior,
  check the screens with the project's verify-screens skill if it has one,
  verify acceptance criteria, and show the diff. Covers the whole
  issue branch — the commits /implement made plus any uncommitted changes.
  Run this after /implement has finished.
  Use when the user says "review issue N", "review the changes", "/review N", or similar.
  Must be run from inside the worktree directory for the issue.
---

# Review Skill

Review implemented code, verify acceptance criteria, and prepare for commit.

`/implement` commits once per acceptance criterion, so by the time this runs
most of the work is already committed and `git diff HEAD` shows little or
nothing. Every step below covers the whole branch: the commits since it left
the default branch, plus anything uncommitted.

---

## Instructions

### 1. Get the issue number

- If `$ARGUMENTS` is provided, use it as the issue number.
- Otherwise, ask: "Which issue number should I review?"

### 2. Find where the branch starts

```bash
gh repo view --json defaultBranchRef --jq .defaultBranchRef.name
git merge-base HEAD origin/{default branch}
```

Note the hash the second command prints: it is `{base}` below. `git diff {base}`
shows the whole branch, committed and uncommitted.

### 3. Run /code-review

Invoke `/code-review medium --fix` to review the branch for correctness bugs and
apply fixes for the findings. Pass no target: with none, it reviews the whole
branch against the default branch, uncommitted changes included. Report what
was found and fixed before proceeding.

### 4. Run /simplify

After the /code-review fixes are applied, invoke `/simplify git diff {base}`
(with the hash filled in) to review the branch for quality and reuse issues,
and apply any fixes found. `/simplify` has no fixed scope of its own, so
without this target it may look only at uncommitted changes.

### 5. Check the docs

Docs drift when a change leaves an old statement standing in a file it never
touched, so the diff alone cannot show the problem. Search all of the project's
docs (`docs/`, `README.md`, `CLAUDE.md`, or wherever it describes its behavior),
not only the ones this branch edited.

1. From `git diff {base}`, list what changed for users and callers: displayed
   items and wording, rules and calculations, URLs and parameters, data schema,
   directory layout. Include what was removed. If nothing did (a pure
   refactoring, for example), say so and skip the rest of this step.
2. Search the docs for each item, by its old and new names and by the words the
   docs would use for it, and read the sections found. One rule may be described
   in several places.
3. Compare them with the final code, down to exact wording and values. Docs
   written before the implementation often differ from what was built.

Fix statements that this branch made wrong, and add what is missing. Where the
same rule is written twice, keep one and refer to it from the other. If the code
looks wrong rather than the docs, do not rewrite the docs to match it: fix the
code if the issue or the docs settle the behavior, otherwise ask the user.
Report older mismatches separately and suggest an issue for them.

Show which items were checked, where they are described, and what was fixed.

### 6. Check the screens

Do this step only when both hold; otherwise say in one line why it was skipped:

- The project has its own verify-screens skill (`.claude/skills/verify-screens/SKILL.md`).
- The branch changes something that can affect a screen: templates, styles,
  front-end code, or the handlers and logic whose results are displayed.
  Changes to docs, tests or CI alone do not.

Invoke `/verify-screens`. It comes after the fixes above so that it checks the code
that will be in the PR. It only reports, so handle what it finds:

- Caused by this branch: fix it, then run `/verify-screens` again.
- Older than this branch: leave it, and suggest a separate issue to the user.

Pass on its report, including what it did not check.

### 7. Verify 達成基準

Re-read each checklist item from the issue body and confirm it is satisfied by
the implemented code. If any item is missing, note it for the user.

For each verified item, check it off in the issue:

```bash
gh issue edit {number} --body "..."
```

Show a summary of verified items before proceeding.

### 8. Show the diff for review

```bash
git log --oneline {base}..HEAD
git diff --stat {base}
git diff HEAD
```

The first two show everything the PR will contain; the last shows the fixes
this review made, which are not committed yet.

If there are uncommitted fixes, tell the user: "Review complete. Please review
the changes above and run /commit when ready, then `/pr {number}` to push and
open the PR." If there are none, say that nothing is left to commit and that
`/pr {number}` pushes the branch and opens the PR.

Do NOT invoke /commit automatically.

---

## Arguments

`$ARGUMENTS` — Optional. The issue number to review.
