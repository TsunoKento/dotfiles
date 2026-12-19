# Simulated environment (do not run commands; these are their outputs)

Working directory: /Users/kento/workspace/habit-game-issue-52 (the Go habit tracker "habit-game")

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
issue-52-csrf-protection

$ git status --short --branch
## issue-52-csrf-protection

$ gh repo view --json defaultBranchRef --jq .defaultBranchRef.name
main

$ git log origin/main..HEAD
7c1d9e0 docs(spec): describe rejecting cross-origin POST requests
    Spec 9.4 only said to keep external publication in mind. State that
    every POST route rejects cross-origin requests with 403, decided in
    issue #52, before implementing it.
    Refs: #52

$ git diff --stat origin/main...HEAD
 docs/routing.md       |  6 ++++++
 docs/specification.md | 11 +++++++----
 2 files changed, 13 insertions(+), 4 deletions(-)

$ gh pr view --json number,url,state,isDraft,title,body
no pull requests found for branch "issue-52-csrf-protection"

$ gh api "repos/{owner}/{repo}/issues/52/parent" --jq .number
gh: No parent issue found (HTTP 404)

$ gh issue view 52
title: POST エンドポイントに CSRF 対策を追加する
## 背景
POST のエンドポイントに CSRF 対策がない。悪意のあるページがフォームを自動送信すると、ブラウザ経由でローカルのアプリに達成記録の追加・取り消しや基本経験値の変更ができてしまう。仕様 9.4 では「外部公開時に備え、テンプレートエスケープや入力値バリデーションを意識する」としている。
## 達成基準
- [ ] 別オリジンのページからの POST がすべての POST ルートで拒否される（403）
- [ ] 同一オリジンからのフォーム送信は従来どおり動作する
- [ ] クロスオリジンの POST が拒否されることと、同一オリジンの POST が通ることを `httptest` のハンドラテストで確認する
- [ ] 既存テストが通る
## 注釈
- 候補: Go 1.25 で追加された `net/http` の `CrossOriginProtection`（`Sec-Fetch-Site` / `Origin` ヘッダで判定し、トークンは不要）で `handler.New` の mux を包む
- ログイン・セッションがないため、Cookie を使うトークン方式は過剰と思われる

Any other read-only command: assume it returns nothing surprising.
