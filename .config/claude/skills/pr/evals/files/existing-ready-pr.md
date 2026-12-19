# Simulated environment (do not run commands; these are their outputs)

Working directory: /Users/kento/workspace/habit-game-issue-51 (the Go habit tracker "habit-game")

$ cat CLAUDE.md   (excerpt)
### issue の進め方
2. 仕様の確認 — 仕様が変わる場合は、実装の前に docs だけを更新してコミットし、`/pr {N} --draft` でドラフト PR を作る。ユーザーが PR で docs を確認して OK を出したら、残りの達成基準を `/implement` で進める
6. `/pr {N}` — push して、ドラフト PR を Ready for review にする（ドラフト PR がなければ `Closes #{N}` を付けて PR を作成する）
7. `/coderabbit` — CodeRabbit の指摘に対応する
### issue の大きさ
- 親 issue は sub-issue の PR では閉じないため、最後の sub-issue の PR には親 issue の `Closes #{親の番号}` も付ける
### テスト方針
# テスト実行
go test ./...

$ git branch --show-current
issue-51-keep-prs-small

$ git status --short --branch
## issue-51-keep-prs-small...origin/issue-51-keep-prs-small

$ gh repo view --json defaultBranchRef --jq .defaultBranchRef.name
main

$ git log --oneline origin/main..HEAD
0ceb590 docs: keep each PR small in the issue workflow

$ git diff --stat origin/main...HEAD
 CLAUDE.md | 26 +++++++++++++++++---------
 1 file changed, 17 insertions(+), 9 deletions(-)

$ gh pr view --json number,url,state,isDraft,title,body
{"number":56,"url":"https://github.com/TsunoKento/habit-game/pull/56","state":"OPEN","isDraft":false,
 "title":"docs: PR を小さく保てるように開発フローを見直す",
 "body":"## Summary\n\nPR #54（issue #45）は +2,981 / −368 行・28 ファイルになり、PR でまとめて確認するのが大変だった。CLAUDE.md の「issue の進め方」を、PR を小さく保つ流れに直した。\n\n- **1 issue = 1 PR**: ...\n- **仕様の確認**（新しい段階）: ...\n\n## Test plan\n\n- [x] 流れの番号（1〜8）が連番になっていて、TDD・並列作業の節と矛盾しない\n\nCloses #51"}

$ gh api "repos/{owner}/{repo}/issues/51/parent" --jq .number
gh: No parent issue found (HTTP 404)

$ gh issue view 51
title: PR を小さく保てるように開発フローを見直す
(the work is done and every 達成基準 is checked)

Any other read-only command: assume it returns nothing surprising.
