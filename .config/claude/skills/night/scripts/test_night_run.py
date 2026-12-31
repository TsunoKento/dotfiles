"""Run with: python3 -m unittest discover -s <this directory>"""

import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import guard  # noqa: E402
import night_run  # noqa: E402
import report  # noqa: E402

FAKE_GH = """#!/usr/bin/env python3
import json, os, subprocess, sys
args = sys.argv[1:]
state = json.load(open(os.environ["FAKE_STATE"]))
def opt(name): return args[args.index(name) + 1]
if args[:2] == ["repo", "view"]:
    print("main")
elif args[:2] == ["issue", "list"]:
    print(json.dumps([i for i in state["issues"] if opt("--label") in i["labels"]]))
elif args[:2] == ["pr", "list"]:
    if "--head" not in args:
        print(json.dumps(state["open_prs"]))
    else:
        found = subprocess.run(["git", "ls-remote", "origin", "refs/heads/" + opt("--head")],
                               capture_output=True, text=True).stdout.split()
        print(json.dumps([{"number": 1, "url": "https://example.test/pr/1",
                           "isDraft": state["draft"], "headRefOid": found[0]}] if found else []))
else:
    sys.exit("unexpected gh call: %s" % args)
"""

FAKE_CLAUDE = """#!/usr/bin/env python3
import json, os, re, subprocess, sys, time
state = json.load(open(os.environ["FAKE_STATE"]))
number = re.search(r"issue #(\\d+)", sys.argv[2]).group(1)
act = state["acts"][number]
def emit(**e): print(json.dumps(dict(e, session_id="s-" + number)), flush=True)
def git(*a): return subprocess.run(["git", *a], capture_output=True, text=True)
emit(type="system", subtype="init")
if act == "hang":
    time.sleep(60)
if act == "limit":
    emit(type="rate_limit_event", rate_limit_info={"status": "rejected"})
    emit(type="result", is_error=True, api_error_status=429, result="You've hit your session limit")
    sys.exit(1)
if act == "crash":
    sys.exit(1)
if act in ("done", "code-in-draft"):
    open("notes.md" if act == "done" else "main.go", "w").write("x")
    git("add", "-A"); git("commit", "-m", "work")
    pushed = git("push", "-u", "origin", "HEAD")
    if pushed.returncode: sys.exit(pushed.stderr)
if act in ("idea", "idea-with-commit"):
    open(sys.argv[sys.argv.index("--add-dir") + 1] + "/index.html", "w").write("x")
if act == "idea-with-commit":
    git("commit", "--allow-empty", "-m", "work")
status = "blocked" if act == "blocked" else "done"
outcome = {"status": status, "summary": "summary-" + number,
           "decisions": ["decision-" + number], "needs_user": [], "unchecked": []}
text = "I could not finish." if act == "prose" else "```json\\n%s\\n```" % json.dumps(outcome)
emit(type="result", is_error=False, result=text)
"""


def git(*args, cwd, env=None):
    return subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True)


class TempRepo(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.origin = self.root / "origin.git"
        self.repo = self.root / "app"
        git("init", "--bare", "-b", "main", str(self.origin), cwd=self.root)
        git("clone", str(self.origin), str(self.repo), cwd=self.root)
        git("checkout", "-b", "main", cwd=self.repo)
        for key, value in (("user.name", "t"), ("user.email", "t@example.test")):
            git("config", key, value, cwd=self.repo)
        self.commit("first")
        self.assertEqual(git("push", "origin", "main", cwd=self.repo).returncode, 0)

    def commit(self, message, cwd=None):
        git("commit", "--allow-empty", "-m", message, cwd=cwd or self.repo)


class NightRunTest(TempRepo):
    def night(self, acts, *args, mode="night-ok", draft=False, open_prs=()):
        bin_dir = self.root / "bin"
        bin_dir.mkdir(exist_ok=True)
        for name, source in (("gh", FAKE_GH), ("claude", FAKE_CLAUDE),
                             ("caffeinate", "#!/bin/sh\n"), ("docker", "#!/bin/sh\n")):
            (bin_dir / name).write_text(source)
            (bin_dir / name).chmod(0o755)
        state = self.root / "state.json"
        state.write_text(json.dumps({
            "issues": [{"number": n, "title": f"title-{n}", "labels": [mode]} for n in acts],
            "acts": acts, "draft": draft, "open_prs": list(open_prs)}))
        until = (dt.datetime.now() + dt.timedelta(hours=3)).strftime("%H:%M")
        env = {**os.environ, "HOME": str(self.root), "FAKE_STATE": str(state),
               "PATH": f"{bin_dir}:{os.environ['PATH']}"}
        self.output = subprocess.run(
            [sys.executable, str(SCRIPTS / "night_run.py"), "--until", until, *args],
            cwd=self.repo, env=env, capture_output=True, text=True)
        self.assertEqual(self.output.returncode, 0, self.output.stderr)
        report = self.root / ".claude/night/app/latest/report.html"
        return report.read_text() if report.exists() else ""

    def test_works_through_every_issue_and_reports_each(self):
        report = self.night({1: "done", 2: "done"})
        self.assertIn('id="issue-1" data-status="done"', report)
        self.assertIn('id="issue-2" data-status="done"', report)
        self.assertIn("decision-1", report)
        self.assertIn("claude --resume s-1", report)
        self.assertIn("対象の issue をすべて処理した", report)

    def test_stops_at_the_usage_limit(self):
        report = self.night({1: "limit", 2: "done"})
        self.assertIn('id="issue-1" data-status="limit"', report)
        self.assertNotIn('id="issue-2"', report)
        self.assertIn("終了 / 利用上限に達した", report)

    def test_cuts_off_an_issue_that_takes_too_long_and_goes_on(self):
        report = self.night({1: "hang", 2: "done"}, "--issue-minutes", "0.05")
        self.assertIn('id="issue-1" data-status="timeout"', report)
        self.assertIn('id="issue-2" data-status="done"', report)

    def test_stops_after_two_failures_in_a_row(self):
        report = self.night({1: "crash", 2: "crash", 3: "done"})
        self.assertIn('id="issue-2" data-status="failed"', report)
        self.assertNotIn('id="issue-3"', report)
        self.assertIn("2件続けて失敗した", report)

    def test_a_blocked_issue_does_not_count_as_a_failure(self):
        report = self.night({1: "crash", 2: "blocked", 3: "crash", 4: "done"})
        self.assertIn('id="issue-2" data-status="blocked"', report)
        self.assertIn('id="issue-4" data-status="done"', report)

    def test_a_reply_without_a_result_is_a_failure_and_is_quoted(self):
        report = self.night({1: "prose"})
        self.assertIn('id="issue-1" data-status="failed"', report)
        self.assertIn("I could not finish.", report)

    def test_gives_the_reviewer_a_branch_to_compare_with(self):
        git("remote", "set-head", "origin", "--delete", cwd=self.repo)
        self.night({1: "done"})
        self.assertEqual(git("rev-parse", "origin/HEAD", cwd=self.repo).stdout,
                         git("rev-parse", "origin/main", cwd=self.repo).stdout)

    def test_does_not_believe_done_without_a_pr(self):
        self.assertIn("PR がない", self.night({1: "nothing"}))

    def test_does_not_believe_done_when_the_pr_is_still_a_draft(self):
        self.assertIn("PR がドラフトのまま", self.night({1: "done"}, draft=True))

    def test_draft_mode_accepts_docs_only(self):
        self.assertIn('id="issue-1" data-status="done"', self.night({1: "done"}, mode="night-draft", draft=True))

    def test_draft_mode_reports_code_changes(self):
        report = self.night({1: "code-in-draft"}, mode="night-draft", draft=True)
        self.assertIn("docs 以外も変更されている: main.go", report)

    def test_skips_issues_already_in_progress(self):
        git("branch", "issue-1-something", cwd=self.repo)
        report = self.night({1: "done", 2: "done", 3: "done"},
                            open_prs=[{"number": 9, "headRefName": "issue-2-x", "isDraft": False}])
        self.assertIn("#1 title-1: 作業途中のブランチ issue-1-something がある", report)
        self.assertIn("#2 title-2: PR #9 がすでに開いている", report)
        self.assertIn('id="issue-3" data-status="done"', report)

    def draft_with_docs(self):
        """Set up issue 1 as night-draft leaves it: a worktree and a pushed docs commit."""
        worktree = self.root / "app-issue-1"
        git("worktree", "add", "-b", "issue-1-spec", str(worktree), "main", cwd=self.repo)
        self.commit("docs", cwd=worktree)
        git("push", "origin", "HEAD", cwd=worktree)
        head = git("rev-parse", "HEAD", cwd=worktree).stdout.strip()
        return worktree, {"number": 9, "headRefName": "issue-1-spec", "isDraft": True,
                          "headRefOid": head}

    def test_implements_an_approved_draft_in_its_own_branch(self):
        worktree, pr = self.draft_with_docs()
        report = self.night({1: "done"}, open_prs=[pr])
        self.assertIn('id="issue-1" data-status="done"', report)
        log = git("log", "--format=%s", "origin/issue-1-spec", cwd=worktree).stdout.split()
        self.assertEqual(log, ["work", "docs", "first"])

    def test_does_not_write_a_second_draft(self):
        _, pr = self.draft_with_docs()
        report = self.night({1: "done", 2: "done"}, mode="night-draft", draft=True, open_prs=[pr])
        self.assertIn("#1 title-1: PR #9 がすでに開いている", report)

    def test_does_not_continue_a_draft_with_work_in_progress(self):
        worktree, pr = self.draft_with_docs()
        (worktree / "half.md").write_text("x")
        report = self.night({1: "done", 2: "done"}, open_prs=[pr])
        self.assertIn("コミットされていない変更がある", report)

    def test_does_not_continue_a_draft_that_differs_from_its_pr(self):
        worktree, pr = self.draft_with_docs()
        self.commit("not pushed", cwd=worktree)
        report = self.night({1: "done", 2: "done"}, open_prs=[pr])
        self.assertIn("手元のブランチが PR #9 と一致しない", report)

    def test_idea_mode_links_the_proposal_and_leaves_no_trace_in_the_repository(self):
        report = self.night({1: "idea"}, mode="night-idea")
        self.assertIn('id="issue-1" data-status="done"', report)
        self.assertIn('href="issue-1/index.html"', report)
        self.assertTrue((self.root / ".claude/night/app/latest/issue-1/index.html").exists())
        self.assertFalse((self.root / "app-issue-1").exists())
        self.assertEqual(git("branch", "--list", "issue-*", cwd=self.repo).stdout, "")

    def test_idea_mode_needs_a_page(self):
        self.assertIn("案のページがない", self.night({1: "nothing"}, mode="night-idea"))

    def test_idea_mode_keeps_and_reports_commits(self):
        report = self.night({1: "idea-with-commit"}, mode="night-idea")
        self.assertIn("案だけのモードなのにコミットがある", report)
        self.assertTrue((self.root / "app-issue-1").exists())

    def test_does_not_repeat_a_proposal(self):
        self.night({1: "idea"}, mode="night-idea")
        self.night({1: "idea"}, "--dry-run", mode="night-idea")
        self.assertIn("対象外: #1 title-1（案がすでにある", self.output.stdout)

    def test_dry_run_changes_nothing(self):
        self.night({1: "done"}, "--dry-run")
        self.assertIn("対象: #1 title-1 (night-ok)", self.output.stdout)
        self.assertFalse((self.root / ".claude").exists())
        self.assertFalse((self.root / "app-issue-1").exists())


class ReportTest(unittest.TestCase):
    ISSUES = [{"number": 1, "title": "a <b> title", "mode": "night-ok"},
              {"number": 2, "title": "second", "mode": "night-ok"}]

    def page(self, ended=None, **fields):
        entry = {**night_run.failed_entry(self.ISSUES[0], "s"), **fields}
        return report.render("app", "2026-12-25 23:00", self.ISSUES, [], [entry], ended)

    def test_text_from_a_session_cannot_become_markup(self):
        page = self.page(summary="<script>x</script> `<i>`", decisions=["<img src=x>"])
        self.assertNotRegex(page, "<script|<img|<i>|<b>")
        self.assertIn("a &lt;b&gt; title", page)

    def test_links_urls_and_marks_code(self):
        page = self.page(summary="PR（https://example.test/pr/1）で `go test` を実行")
        self.assertIn('<a href="https://example.test/pr/1">https://example.test/pr/1</a>）', page)
        self.assertIn("<code>go test</code>", page)

    def test_what_the_user_must_do_comes_first(self):
        page = self.page(needs_user=["decide this"], decisions=["chose that"])
        self.assertLess(page.index("decide this"), page.index("結果の一覧"))
        self.assertLess(page.index("結果の一覧"), page.index("chose that"))

    def test_shows_issues_not_finished_when_the_run_was_killed(self):
        page = self.page()
        self.assertIn("途中で強制終了", page)
        self.assertIn("終わっていない issue</h2><ul><li>#2 second", page)


class EndTimeTest(unittest.TestCase):
    def test_started_before_midnight_ends_the_next_morning(self):
        end = night_run.next_occurrence("04:00", dt.datetime(2026, 12, 25, 23, 0))
        self.assertEqual(end, dt.datetime(2026, 12, 26, 4, 0))

    def test_started_after_midnight_ends_the_same_morning(self):
        end = night_run.next_occurrence("04:00", dt.datetime(2026, 12, 26, 1, 0))
        self.assertEqual(end, dt.datetime(2026, 12, 26, 4, 0))


class PushTest(TempRepo):
    def setUp(self):
        super().setUp()
        hooks = self.root / "hooks"
        night_run.prepare_git_hooks(self.repo, hooks)
        self.env = night_run.session_env("issue-1-night", hooks)
        git("checkout", "-b", "issue-1-night", cwd=self.repo)
        self.commit("work")

    def push(self, *args):
        return git("push", *args, cwd=self.repo, env=self.env).returncode == 0

    def test_allows_its_own_branch_again_and_again(self):
        self.assertTrue(self.push("-u", "origin", "HEAD"))
        self.commit("more")
        self.assertTrue(self.push("origin", "HEAD"))

    def test_rejects_main_and_other_branches(self):
        git("branch", "-f", "main", "HEAD", cwd=self.repo)
        self.assertFalse(self.push("origin", "HEAD:main"))
        self.assertFalse(self.push("origin", "HEAD:refs/heads/other"))
        self.assertFalse(self.push("origin", "--all"))

    def test_rejects_force_push_and_deletion(self):
        self.assertTrue(self.push("origin", "HEAD"))
        git("commit", "--amend", "--allow-empty", "-m", "rewritten", cwd=self.repo)
        self.assertFalse(self.push("--force", "origin", "HEAD"))
        self.assertFalse(self.push("origin", "+HEAD:issue-1-night"))
        self.assertFalse(self.push("origin", ":issue-1-night"))


class GuardTest(unittest.TestCase):
    def test_denies(self):
        for command in (
            "gh pr merge 1 --squash", "gh -R o/r pr merge 1", "cd x && gh pr merge",
            "gh api -X PUT repos/o/r/pulls/1/merge", "gh api repos/o/r/merges -f base=main",
            "gh api graphql -f query='mutation { mergePullRequest(input: {}) { x } }'",
            "gh api -X PATCH repos/o/r/git/refs/heads/main",
            "git push --no-verify", "git commit --no-verify -m x",
            "git -c core.hooksPath=/dev/null push", "env -u GIT_CONFIG_COUNT git push",
            "NIGHT_BRANCH=main git push origin HEAD:main",
            "git push -f", "git -C x push --force-with-lease origin HEAD", "git push origin -d b",
        ):
            with self.subTest(command):
                self.assertIsNotNone(guard.denied_reason(command))

    def test_allows_what_the_workflow_uses(self):
        for command in (
            "git push -u origin HEAD", "git push -u origin HEAD && gh pr create --base main --title x",
            "gh pr create --title x --body 'Do not merge before #1'", "gh pr ready 1",
            "gh pr view 1 --json mergeable", "git merge-base HEAD origin/main",
            "gh api repos/{owner}/{repo}/issues/1/parent --jq .number",
            "gh issue edit 1 --body x", "docker rm -fv app-verify",
        ):
            with self.subTest(command):
                self.assertIsNone(guard.denied_reason(command))


if __name__ == "__main__":
    unittest.main()
