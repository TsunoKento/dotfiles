#!/usr/bin/env python3
"""Give each labelled issue to a fresh `claude -p` session, and report as it goes."""

import argparse
import datetime as dt
import fcntl
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import report

SCRIPTS = Path(__file__).resolve().parent
WORKER_RULES = SCRIPTS.parent / "worker.md"
MODES = ("night-ok", "night-draft", "night-idea")
MIN_START_SECONDS = 10 * 60
MAX_CONSECUTIVE_FAILURES = 2
KILL_GRACE_SECONDS = 20

SESSION_STATUSES = ("done", "blocked", "failed")
RESULT_LISTS = ("decisions", "needs_user", "unchecked")


def run(*args, cwd=None, check=True):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise RuntimeError(f"{' '.join(args)}: {result.stderr.strip()}")
    return result.stdout.strip()


def next_occurrence(hhmm, now):
    hour, minute = map(int, hhmm.split(":"))
    end = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return end if end > now else end + dt.timedelta(days=1)


def main_worktree():
    first = run("git", "worktree", "list", "--porcelain").splitlines()[0]
    return Path(first[len("worktree "):])


def select_issues(repo, only):
    """Return (issues to run, [(issue, reason it is skipped)])."""
    issues = {}
    for mode in MODES:
        listed = run("gh", "issue", "list", "--state", "open", "--label", mode,
                     "--limit", "100", "--json", "number,title", cwd=repo)
        for issue in sorted(json.loads(listed), key=lambda i: i["number"]):
            # An issue with both labels gets the more cautious mode.
            issues.pop(issue["number"], None)
            issues[issue["number"]] = {**issue, "mode": mode}
    prs = json.loads(run("gh", "pr", "list", "--state", "open", "--limit", "100",
                         "--json", "number,headRefName,isDraft,headRefOid",
                         cwd=repo))
    branches = run("git", "for-each-ref", "--format=%(refname:short)",
                   "refs/heads", cwd=repo).splitlines()

    todo, skipped = [], []
    for number, issue in issues.items():
        if only and number != only:
            continue
        prefix = f"issue-{number}-"
        pr = next((p for p in prs if p["headRefName"].startswith(prefix)), None)
        branch = next((b for b in branches if b.startswith(prefix)), None)
        if pr and pr["isDraft"] and issue["mode"] == "night-ok":
            problem = check_resumable(repo, number, pr)
            if problem:
                skipped.append((issue, problem))
            else:
                todo.append({**issue, "branch": pr["headRefName"]})
        elif issue["mode"] == "night-idea" and find_proposal(repo, number):
            skipped.append((issue, f"案がすでにある: {find_proposal(repo, number)}"))
        elif pr:
            skipped.append((issue, f"PR #{pr['number']} がすでに開いている"))
        elif branch:
            skipped.append((issue, f"作業途中のブランチ {branch} がある"))
        elif worktree_path(repo, number).exists():
            skipped.append((issue, f"{worktree_path(repo, number)} がすでにある"))
        else:
            todo.append(issue)
    return todo, skipped


def project_dir(repo):
    return Path.home() / ".claude" / "night" / repo.name


def find_proposal(repo, number):
    return next(project_dir(repo).glob(f"2*/issue-{number}/index.html"), None)


def check_resumable(repo, number, pr):
    """Return why the work on a draft PR cannot be continued, or None."""
    worktree = worktree_path(repo, number)
    if not worktree.exists():
        return f"ドラフト PR #{pr['number']} の worktree {worktree} がない"
    if run("git", "branch", "--show-current", cwd=worktree) != pr["headRefName"]:
        return f"{worktree} が PR #{pr['number']} のブランチになっていない"
    if run("git", "status", "--porcelain", cwd=worktree):
        return f"{worktree} にコミットされていない変更がある"
    if run("git", "rev-parse", "HEAD", cwd=worktree) != pr["headRefOid"]:
        return f"手元のブランチが PR #{pr['number']} と一致しない"
    return None


def worktree_path(repo, number):
    return repo.parent / f"{repo.name}-issue-{number}"


def port_in_use(port):
    return subprocess.run(["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN"],
                          capture_output=True).returncode == 0


def assign_port(repo, worktree):
    rules = worktree / "CLAUDE.md"
    if not rules.exists() or "APP_PORT" not in rules.read_text():
        return
    used = set()
    for line in run("git", "worktree", "list", "--porcelain", cwd=repo).splitlines():
        if not line.startswith("worktree ") or line == f"worktree {worktree}":
            continue
        env = Path(line[len("worktree "):]) / ".env"
        ports = [l.split("=", 1)[1] for l in env.read_text().splitlines()
                 if l.startswith("APP_PORT=")] if env.exists() else []
        used.update(ports or ["8080"])
    port = 8000
    while str(port) in used or port_in_use(port):
        port += 1
    (worktree / ".env").write_text(f"APP_PORT={port}\n")


def prepare_worktree(repo, base, issue):
    worktree = worktree_path(repo, issue["number"])
    run("git", "fetch", "origin", base, cwd=repo)
    # /code-review compares with origin/HEAD, which not every clone has.
    run("git", "remote", "set-head", "origin", base, cwd=repo)
    if "branch" in issue:
        return worktree, issue["branch"]
    branch = f"issue-{issue['number']}-night"
    # --no-track: with origin/main as upstream, a bare `git push` could target main.
    run("git", "worktree", "add", "--no-track", "-b", branch, str(worktree),
        f"origin/{base}", cwd=repo)
    assign_port(repo, worktree)
    return worktree, branch


def prepare_git_hooks(repo, directory):
    """Combine the repository's own hooks with the pre-push guard."""
    directory.mkdir()
    own = Path(run("git", "rev-parse", "--path-format=absolute", "--git-path",
                   "hooks", cwd=repo))
    if own.is_dir():
        for hook in own.iterdir():
            if hook.suffix != ".sample" and hook.name != "pre-push":
                (directory / hook.name).symlink_to(hook)
    (directory / "pre-push").symlink_to(SCRIPTS / "git-hooks" / "pre-push")


def session_env(branch, git_hooks):
    env = dict(os.environ)
    # With an API key the session would be billed per token instead of using the plan.
    env.pop("ANTHROPIC_API_KEY", None)
    # The watchdog waits for the limit to reset, which would hide that it was reached.
    env.pop("CLAUDE_CODE_RETRY_WATCHDOG", None)
    env.update(NIGHT_BRANCH=branch, GIT_CONFIG_COUNT="1",
               GIT_CONFIG_KEY_0="core.hooksPath", GIT_CONFIG_VALUE_0=str(git_hooks))
    return env


def claude_command(issue, proposal):
    guard = {"type": "command", "command": f"python3 '{SCRIPTS / 'guard.py'}'",
             "timeout": 10, "onFailure": "block"}
    settings = {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [guard]}]}}
    prompt = (f"issue #{issue['number']}「{issue['title']}」を、モード `{issue['mode']}` で"
              "進めてください。手順と判断の基準は Unattended session rules に従ってください。")
    if proposal:
        prompt += f"案のページは {proposal / 'index.html'} に作ってください。"
    return ["claude", "-p", prompt,
            "--append-system-prompt", WORKER_RULES.read_text(),
            "--permission-mode", "auto", "--permission-prompts", "none",
            "--settings", json.dumps(settings),
            # Connectors could reach GitHub without passing the guard.
            "--strict-mcp-config",
            # Not --json-schema: subagents get it too, and the one that runs
            # /code-review then answers in that format and its report is lost.
            "--output-format", "stream-json", "--verbose",
            *(["--add-dir", str(proposal)] if proposal else [])]


def stop_group(process):
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            break
        try:
            process.wait(timeout=KILL_GRACE_SECONDS)
        except subprocess.TimeoutExpired:
            continue
    process.wait()


def run_session(issue, proposal, worktree, env, log, stop_at):
    """Run one session. Return why it was cut short, or None if it ended by itself."""
    with open(log, "w") as out, open(log.with_suffix(".err"), "w") as err:
        process = subprocess.Popen(claude_command(issue, proposal), cwd=worktree, env=env,
                                   stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                   start_new_session=True)
        try:
            # Not wait(timeout=...): its clock stops while the Mac sleeps.
            while process.poll() is None:
                if time.time() >= stop_at:
                    stop_group(process)
                    return "timeout"
                time.sleep(1)
        except KeyboardInterrupt:
            stop_group(process)
            return "interrupted"
    return None


def parse_outcome(text):
    """Read the JSON object that ends a session's last reply, or return None."""
    start, end = text.find("{"), text.rfind("}")
    try:
        outcome = json.loads(text[start:end + 1])
    except ValueError:
        return None
    if outcome.get("status") not in SESSION_STATUSES or not outcome.get("summary"):
        return None
    if not all(isinstance(outcome.get(key), list) for key in RESULT_LISTS):
        return None
    return outcome


def read_log(log):
    """Return (outcome, session id, whether the plan's limit is used up)."""
    session_id, result, limits = None, {}, {}
    for line in log.read_text().splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue  # the last line is cut off when the session was killed
        session_id = event.get("session_id") or session_id
        if event.get("type") == "result":
            result = event
        elif event.get("type") == "rate_limit_event":
            limits = event.get("rate_limit_info", {})

    text = result.get("result") or ""
    outcome = None if result.get("is_error") else parse_outcome(text)
    limited = bool(limits.get("isUsingOverage"))
    if outcome is None:
        limited = (limited or limits.get("status") == "rejected"
                   or result.get("api_error_status") == 429)
        reason = text or "結果を返さずに終了した"
        outcome = {"status": "limit" if limited else "failed", "summary": reason}
    return outcome, session_id, limited


def check_done(issue, proposal, worktree, branch, base):
    """Return what contradicts a session's claim that it is done, or None."""
    if run("git", "status", "--porcelain", cwd=worktree):
        return "コミットされていない変更が残っている"
    if proposal:
        if not (proposal / "index.html").exists():
            return "案のページがない"
        if run("git", "rev-list", f"origin/{base}..HEAD", cwd=worktree):
            return "案だけのモードなのにコミットがある"
        return None
    pr = find_pr(worktree, branch)
    if not pr:
        return "PR がない"
    if run("git", "rev-parse", "HEAD", cwd=worktree) != pr["headRefOid"]:
        return "push されていないコミットがある"
    draft = issue["mode"] == "night-draft"
    if pr["isDraft"] != draft:
        return "PR がドラフトになっていない" if draft else "PR がドラフトのまま"
    if draft:
        files = run("git", "diff", "--name-only", f"origin/{base}...HEAD", cwd=worktree)
        code = [f for f in files.splitlines() if not f.endswith(".md")]
        if code:
            return f"docs 以外も変更されている: {', '.join(code)}"
    return None


def find_pr(worktree, branch):
    prs = json.loads(run("gh", "pr", "list", "--state", "open", "--head", branch,
                         "--json", "number,url,isDraft,headRefOid", cwd=worktree))
    return prs[0] if prs else None


def leftover_containers(worktree):
    if not shutil.which("docker"):
        return []
    names = run("docker", "ps", "--filter", f"name={worktree.name}",
                "--format", "{{.Names}}", check=False)
    return names.splitlines()


def failed_entry(issue, reason):
    """Return the report entry of an issue whose session could not be run or read."""
    return {**issue, "status": "failed", "summary": reason, "minutes": 0, "pr": None,
            "proposal": None, "commits": [], "containers": [], "facts": [], **{key: [] for key in RESULT_LISTS}}


def report_entry(issue, outcome, minutes, worktree, branch, base, session_id, log):
    dirty = run("git", "status", "--porcelain", cwd=worktree)
    facts = [("モード", f"`{issue['mode']}`"),
             ("worktree", f"`{worktree}`" + ("（未コミットの変更あり）" if dirty else "")),
             ("ログ", f"`{log}`")]
    if session_id:
        facts.append(("続きから開く", f"`cd {worktree} && claude --resume {session_id}`"))
    commits = run("git", "log", "--format=`%h` %s", f"origin/{base}..HEAD", cwd=worktree)
    return {**failed_entry(issue, ""), **outcome, "minutes": minutes,
            "pr": find_pr(worktree, branch), "commits": commits.splitlines(),
            "containers": leftover_containers(worktree), "facts": facts}


def work_on(issue, repo, base, run_dir, git_hooks, stop_at):
    """Work on one issue. Return (report entry, whether the limit is used up)."""
    started = time.time()
    worktree, branch = prepare_worktree(repo, base, issue)
    log = run_dir / f"issue-{issue['number']}.jsonl"
    proposal = None
    if issue["mode"] == "night-idea":
        proposal = run_dir / f"issue-{issue['number']}"
        proposal.mkdir()
    cut_short = run_session(issue, proposal, worktree, session_env(branch, git_hooks), log, stop_at)
    outcome, session_id, limited = read_log(log)
    if cut_short:
        outcome = {"status": cut_short, "summary": "作業の途中で止めた。"}
        limited = False
    elif outcome["status"] == "done":
        problem = check_done(issue, proposal, worktree, branch, base)
        if problem:
            outcome = {**outcome, "status": "failed",
                       "summary": f"完了と報告されたが、{problem}。\n\n{outcome['summary']}"}
    minutes = round((time.time() - started) / 60)
    entry = report_entry(issue, outcome, minutes, worktree, branch, base, session_id, log)
    if proposal and (proposal / "index.html").exists():
        # Relative, so that the link works wherever the run's directory is opened from.
        entry["proposal"] = f"{proposal.name}/index.html"
    if proposal and entry["status"] == "done":
        # Nothing was committed here, and a leftover branch would block later nights.
        run("git", "worktree", "remove", str(worktree), cwd=repo)
        run("git", "branch", "-D", branch, cwd=repo)
        entry["facts"] = [("モード", f"`{issue['mode']}`"), ("ログ", f"`{log}`")]
    return entry, limited


def run_all(issues, repo, base, run_dir, end, issue_seconds, add_entry):
    """Work through the issues. Return why the run ended."""
    git_hooks = run_dir / "git-hooks"
    prepare_git_hooks(repo, git_hooks)
    failures = 0
    for issue in issues:
        remaining = end.timestamp() - time.time()
        if remaining < MIN_START_SECONDS:
            return f"終了時刻（{end:%H:%M}）が近い"
        print(f"{dt.datetime.now():%H:%M} #{issue['number']} {issue['title']}", flush=True)
        stop_at = time.time() + min(remaining, issue_seconds)
        try:
            entry, limited = work_on(issue, repo, base, run_dir, git_hooks, stop_at)
        except (RuntimeError, OSError, ValueError) as error:
            entry, limited = failed_entry(issue, str(error)), False
        add_entry(entry)
        if entry["status"] == "interrupted":
            return "手動で止めた"
        if limited:
            return "利用上限に達した"
        failures = failures + 1 if entry["status"] in ("failed", "timeout") else 0
        if failures == MAX_CONSECUTIVE_FAILURES:
            return f"{failures}件続けて失敗した"
    return "対象の issue をすべて処理した"


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--until", default="04:00", metavar="HH:MM")
    parser.add_argument("--issue", type=int, metavar="N", help="only this labelled issue")
    parser.add_argument("--issue-minutes", type=float, default=120, metavar="M",
                        help="time limit for one issue")
    parser.add_argument("--dry-run", action="store_true", help="show what would run")
    return parser.parse_args()


def main():
    args = parse_args()
    start = dt.datetime.now()
    end = next_occurrence(args.until, start)
    repo = main_worktree()
    base = run("gh", "repo", "view", "--json", "defaultBranchRef",
               "--jq", ".defaultBranchRef.name", cwd=repo)
    issues, skipped = select_issues(repo, args.issue)

    print(f"終了時刻: {end:%m/%d %H:%M}")
    for issue in issues:
        resumed = f"、{issue['branch']} の続き" if "branch" in issue else ""
        print(f"対象: #{issue['number']} {issue['title']} ({issue['mode']}{resumed})")
    for issue, reason in skipped:
        print(f"対象外: #{issue['number']} {issue['title']}（{reason}）")
    if args.dry_run or not issues:
        if not issues:
            print("対象の issue がありません")
        return 0

    reports = project_dir(repo)
    reports.mkdir(parents=True, exist_ok=True)
    lock = open(reports / "lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("別の夜間実行が動いています")

    run_dir = reports / f"{start:%Y-%m-%d-%H%M%S}"
    run_dir.mkdir()
    latest = reports / "latest"
    latest.unlink(missing_ok=True)
    latest.symlink_to(run_dir.name)
    page = run_dir / "report.html"
    entries = []

    def write_page(ended=None):
        # Replace the file in one step, so that a kill cannot leave half a page.
        draft = page.with_suffix(".tmp")
        draft.write_text(report.render(repo.name, f"{start:%Y-%m-%d %H:%M}", issues,
                                       skipped, entries, ended))
        draft.replace(page)

    def add_entry(entry):
        entries.append(entry)
        write_page()

    write_page()

    if shutil.which("caffeinate"):
        subprocess.Popen(["caffeinate", "-is", "-w", str(os.getpid())])
    ended = run_all(issues, repo, base, run_dir, end, args.issue_minutes * 60, add_entry)
    write_page(f"{dt.datetime.now():%Y-%m-%d %H:%M} 終了 / {ended}")
    print(f"{ended}\n報告: {page}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
