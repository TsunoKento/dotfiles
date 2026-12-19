---
name: pr
description: >
  Push the issue branch and open its GitHub pull request. With --draft, opens a
  draft PR holding only the spec (docs) changes, so the user can read the spec
  before implementation starts. Without it, opens the PR for review once the work
  is done: creates it, or rewrites the existing draft's title and body for the
  whole branch and marks it ready for review. Writes a Japanese title with a
  Conventional Commits prefix and closes the issue (and the parent issue, on the
  last sub-issue). Use when the user says "/pr 42", "/pr 42 --draft",
  "push して PR を作って", "ドラフト PR を作って", "PR を Ready にして", or
  otherwise wants an issue branch pushed and its PR opened — typically after
  /review and /commit, or after committing the docs at the spec check.
  Must be run from inside the worktree directory for the issue.
allowed-tools: Bash(git:*) Bash(gh:*)
---

# Pull Request Skill

Push the issue branch and open its pull request. There are two moments for it
in the issue workflow:

- **`/pr {N} --draft`** — at the spec check, after the docs changes are
  committed. Opens a draft PR so the user can read the spec on GitHub before any
  code is written.
- **`/pr {N}`** — after `/review` and `/commit`. Opens the PR for review: turns
  the draft into a ready PR, or creates the PR if there is no draft.

Running this skill is the go-ahead to push and to open or update the PR, so do
not stop to confirm the title and body: the user has already read the commits
in `/review`, and a PR's text is easy to edit afterwards. Report what you did
at the end instead.

Leave merging to the user, after CodeRabbit and their own review. Do not
force-push or rewrite pushed commits: reviewers' comments point at those
commits.

---

## Instructions

### 1. Get the issue number and the mode

- `$ARGUMENTS` holds the issue number, optionally followed by `--draft`.
- Without a number, take it from the branch name (`issue-{N}-*`). If the branch
  does not have that form, ask.

### 2. Check that the branch is ready to push

```bash
git branch --show-current
git status --short --branch
gh repo view --json defaultBranchRef --jq .defaultBranchRef.name
git log --oneline origin/{default branch}..HEAD
```

The first line of `git status --short --branch` shows whether the remote
branch exists and how many commits it lacks (`[ahead N]`).

- The branch should be `issue-{N}-*`. If it is another issue's branch, the
  session is probably in the wrong worktree: ask before going on.
- If there are uncommitted changes, stop and ask the user to commit them first
  (`/commit`). A PR opened without them would not match what was reviewed.
- If there are no commits ahead of the default branch, there is nothing to open
  a PR for: say so and stop.
- With `--draft`, the branch should hold only docs. If it already has code
  changes, say so and ask whether to open the draft anyway: the point of the
  draft is to read the spec before the code exists.
- Without `--draft`, if there are commits the remote does not have yet, run the
  project's test command if CLAUDE.md names one, and stop if it fails: CI would
  fail anyway, and reviewers would read broken code. If the remote already has
  every commit, there is nothing new to test.

### 3. Find the existing PR and the issue's parent

```bash
gh pr view --json number,url,state,isDraft,title,body
```

"no pull requests found" means there is none yet. If the branch's PR is merged
or closed, stop and tell the user instead of opening another.

```bash
gh api "repos/{owner}/{repo}/issues/{N}/parent" --jq .number
```

Keep `{owner}` and `{repo}` as written: `gh api` fills them in. A 404 ("No
parent issue found") means {N} is not a sub-issue. If it has a parent, list the
parent's open sub-issues:

```bash
gh api "repos/{owner}/{repo}/issues/{parent}/sub_issues" --jq '.[] | select(.state == "open") | .number'
```

If {N} is the only open one, this is the last sub-issue, and its PR closes the
parent as well: GitHub does not close a parent issue when its sub-issues close.

### 4. Write the title and body

Write from the issue and the branch, not from memory of the session, which may
be a different one:

```bash
gh issue view {N}
git log origin/{default branch}..HEAD
git diff --stat origin/{default branch}...HEAD
```

**Title:** `type(scope): 日本語の要約`, with a Conventional Commits prefix and
the summary in Japanese. Choose the type and scope for what the whole issue
delivers, not from the commits so far: a draft that holds only `docs` commits
for a new feature still gets `feat(...)`. The same PR becomes the final one,
so its title then stays right.

**Body** (in Japanese):

```markdown
## Summary

{why: the problem the issue solves, in one or two sentences}

- **{area}**: {what changed}
- **{area}**: {what changed}

## Test plan

- [x] {what was actually checked: the test command, a browser check, ...}

## Notes

{decisions, follow-ups, things left out — omit the section if there are none}

Closes #{N}
Closes #{parent}
```

- Put `Closes #{parent}` only on the last sub-issue's PR.
- In the test plan, list only checks that were actually done, so reviewers can
  rely on it. A check that was not done is either left out or left unchecked
  with the reason.
- For the draft, say in the summary that it is for checking the spec before
  implementation, and list the docs changes. Include the `Closes` lines from
  the start, so that the issue links to the PR right away.

### 5. Push and open or update the PR

```bash
git push -u origin HEAD
```

Then, depending on what step 3 found (pass the body inline):

| PR found | Mode | Do |
|---|---|---|
| none | `--draft` | `gh pr create --draft --base {default branch} --title "..." --body "..."` |
| none | ready | `gh pr create --base {default branch} --title "..." --body "..."` |
| draft | ready | `gh pr edit {pr} --title "..." --body "..."`, then `gh pr ready {pr}` |
| draft | `--draft` | push only; if the docs changed after feedback, update the body to match |
| open, not draft | either | push only; update the body if the new commits add something it does not cover |

When turning the draft into a ready PR, rewrite the body for the whole branch:
the draft's body described only the docs.

```bash
gh pr create --base main --title "feat(history): 履歴を半年前まで表示できるようにする" --body "$(cat <<'EOF'
## Summary
...
EOF
)"
```

### 6. Report

Show the PR URL, whether it is a draft or ready, the title, and the `Closes`
lines. Then the next step:

- After `--draft`: 「PR で docs を確認して、OK なら `/implement {N}` で実装に進んでください。」
- Otherwise: 「CodeRabbit のレビューが付いたら `/coderabbit` で対応してください。」

---

## Arguments

`$ARGUMENTS` — Optional. The issue number, followed by `--draft` for the draft
PR at the spec check.
