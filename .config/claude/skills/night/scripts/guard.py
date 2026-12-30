#!/usr/bin/env python3
"""PreToolUse hook: deny Bash commands that an unattended session must not run.

Which branch a push may update is checked by git-hooks/pre-push, because the
command text alone does not show it. This hook covers what git cannot see, and
the ways to switch that check off.
"""

import json
import re
import sys

FLAGS = r"(?:-\S+(?:\s+[^-\s]\S*)?\s+)*"
DENIED = [
    (rf"\bgh\s+{FLAGS}pr\s+{FLAGS}merge\b", "PR のマージ"),
    (r"\bgh\b[^\n]*\bapi\b[\s\S]*(/merges?\b|mergePullRequest|enablePullRequestAutoMerge"
     r"|mergeBranch|/git/refs|updateRef|/contents/)", "API 経由のマージやブランチの更新"),
    (r"--no-verify\b", "フックの省略"),
    (r"core\.hookspath|GIT_CONFIG|NIGHT_BRANCH", "push の制限の変更"),
    (r"\bgit\b[^\n;&|]*\bpush\b[^\n;&|]*\s(--force\S*|-[a-zA-Z]*f[a-zA-Z]*|--mirror|--delete|-d)(\s|$)",
     "force push とブランチの削除"),
]


def denied_reason(command):
    for pattern, reason in DENIED:
        if re.search(pattern, command, re.IGNORECASE):
            return reason
    return None


if __name__ == "__main__":
    reason = denied_reason(json.load(sys.stdin)["tool_input"]["command"])
    if reason:
        print(f"夜間実行では禁止: {reason}。回避せず、朝の報告に書いてください。", file=sys.stderr)
        sys.exit(2)
