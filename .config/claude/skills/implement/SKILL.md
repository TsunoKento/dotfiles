---
name: implement
description: >
  Implement a GitHub Issue using strict TDD (Red → Green → Refactor per behavior).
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
the smallest testable unit of functionality. Present the list to the user:

```
この issue を以下の振る舞いに分解しました:

1. {behavior 1}
2. {behavior 2}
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

Then continue directly to the next behavior's **Red**. Do NOT stop for user
approval between cycles.

### 5. Completion

After all behaviors are implemented and all tests pass, show a summary:

```
全ての振る舞いを TDD（Red → Green → Refactor）で実装しました。

1. {behavior 1}
2. {behavior 2}
...

変更ファイル:
- {file path}
...

テスト結果: {pass count} passed

`/review {number}` でレビューと検証を行ってください。
```

Do NOT commit.

---

## Arguments

`$ARGUMENTS` — Optional. The issue number to implement.
