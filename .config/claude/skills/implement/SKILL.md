---
name: implement
description: >
  Implement a GitHub Issue using strict TDD (Red → Green → Refactor per behavior),
  committing once per acceptance criterion (達成基準) so the PR can be read commit by commit.
  Run this after /issue has created the issue and worktree. Use when the user says
  "implement issue N", "start implementation", "/implement N", or similar.
  Must be run from inside the worktree directory for the issue.
  Use /review afterwards to review and verify.
effort: medium
---

# Implementation Skill (TDD)

Implement a GitHub Issue one behavior at a time using strict TDD.

---

## TDD Principles

- Only one behavior per cycle
- Write a failing test first — do NOT write any implementation yet
- After adding a test, run it and confirm it fails (Red)
- Write only the minimum implementation to make the test pass (Green)
- Improve the structure without changing behavior, keeping all tests green (Refactor)
- Do NOT anticipate or implement the next requirement
- Keep each change as small as possible

## Commit Principle

Commit once each acceptance criterion (達成基準) is met. One commit for the
whole issue makes the PR one large diff that has to be read in a single pass;
a commit per criterion lets the reviewer read the PR one criterion at a time.

---

## Instructions

### 1. Get the issue number

- If `$ARGUMENTS` is provided, use it as the issue number.
- Otherwise, ask: "Which issue number should I implement?"

### 2. Confirm the worktree

Check that the current directory is the worktree for the issue:

```bash
git branch --show-current
```

The branch should match `issue-{number}-*`. If not, find the issue's worktree
in `git worktree list` and switch the session into it with the `EnterWorktree`
tool (`path` = that worktree's absolute path). If no worktree exists for the
issue, ask the user to run `/issue` first.

### 3. Break down the issue into behaviors

Fetch the issue:

```bash
gh issue view {number}
```

Read the `## 達成基準` checklist. Break each item into individual **behaviors** —
the smallest testable unit of functionality. Present the list to the user,
grouped by criterion, since each group becomes one commit:

```
この issue を以下の振る舞いに分解しました（達成基準ごとにコミットします）:

達成基準 1: {criterion}
  1. {behavior 1}
  2. {behavior 2}
達成基準 2: {criterion}
  3. {behavior 3}
...

最初の振る舞いからテストを書きます。
```

Follow any project conventions defined in `CLAUDE.md`
if present.

### 4. TDD cycle (repeat for each behavior)

#### Red — Write a failing test

Write **only** a test for the current behavior. Do NOT write any implementation.

Run the test and confirm it fails:

```bash
{project's test command}
```

Show the failure output.

#### Green — Write minimal implementation

Write the **minimum** code to make the failing test pass. Do NOT implement
anything beyond what the test requires.

Run the test again and confirm it passes:

```bash
{project's test command}
```

Show the result.

#### Refactor — Improve structure

With all tests green, clean up the code you just wrote (implementation and
test) without changing behavior: remove duplication, improve names, simplify
structure.

- Do NOT add new behavior or change what the tests verify.
- Do NOT weaken, skip, or delete tests to keep them passing.
- If there is nothing worth refactoring, say so and move on.

Run the full test suite and confirm everything still passes:

```bash
{project's test command}
```

Show the result. If a test fails, fix or revert the refactoring until the
suite is green again — never change test expectations to make it pass.

If this was the last behavior of a criterion, commit it (step 5). Then
continue directly to the next behavior's **Red**. Do NOT stop for user
approval between cycles.

### 5. Commit the criterion

With the full test suite green, commit the changes for the criterion just met.

- Stage the files changed for it by path (`git add {paths}`), not `git add -A`,
  so that unrelated files such as local env or scratch output stay out.
- Write the message in Conventional Commits format, following the same rules
  as the `/commit` skill: `type(scope): subject` in the imperative, lowercase,
  no period. In the body, say why: which criterion this meets and any decision
  made on the way. End with `Refs: #{number}`.
- Commit without asking for confirmation, for the same reason the cycles do
  not stop for approval; local commits are still easy to change. Do not push:
  the user reads the commits in `/review` and in the PR before anything
  leaves the machine.
- A criterion met by docs alone (e.g. "update the docs before implementing")
  still gets its own commit. A criterion that needed no change (e.g. "confirm
  that X still holds") gets none.
- If a later criterion needs to change code committed earlier, put that change
  in the later commit, and leave earlier commits as they are so that each one
  still matches its criterion.
- If a commit hook fails, fix the cause and commit again. Skipping hooks with
  `--no-verify` would skip the project's own checks.

### 6. Completion

After all behaviors are implemented, all tests pass and every criterion is
committed, show a summary:

```
全ての振る舞いを TDD（Red → Green → Refactor）で実装し、達成基準ごとにコミットしました。

コミット:
- {short hash} {subject}
- {short hash} {subject}
...

テスト結果: {pass count} passed

`/review {number}` でレビューと検証を行ってください。
```

Do NOT push or open a PR.

---

## Arguments

`$ARGUMENTS` — Optional. The issue number to implement.
