"""Render the report of a night run as one self-contained HTML page."""

import re
from html import escape

STATUS_LABELS = {
    "done": "完了",
    "blocked": "判断待ち",
    "failed": "失敗",
    "timeout": "時間切れ",
    "limit": "利用上限で中断",
    "interrupted": "手動で中断",
}

STYLE = """
:root { color-scheme: light dark; --bg: #fff; --text: #1a1a1a; --sub: #636b74;
  --line: #e2e5e9; --soft: #f5f6f8; --link: #1d4ed8;
  --good: #16703c; --wait: #8a5a00; --bad: #b42318; }
@media (prefers-color-scheme: dark) { :root { --bg: #16181b; --text: #e7e9ec;
  --sub: #9aa3ad; --line: #30353b; --soft: #1f2226; --link: #8ab4ff;
  --good: #6fcf97; --wait: #e5b454; --bad: #ff8f85; } }
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text); line-height: 1.8;
  font-family: system-ui, "Hiragino Sans", sans-serif; }
main { max-width: 50rem; margin: 0 auto; padding: 2.5rem 1.25rem 5rem; }
h1 { font-size: 1.5rem; line-height: 1.4; margin: 0; }
h2 { font-size: 1.2rem; line-height: 1.5; margin: 3rem 0 .75rem; }
h3 { font-size: 1rem; margin: 1.5rem 0 .25rem; }
p { margin: .5rem 0; }
ul { margin: .25rem 0; padding-left: 1.4rem; }
li { margin: .4rem 0; }
a { color: var(--link); }
code { font: .875em ui-monospace, monospace; background: var(--soft);
  padding: .1em .3em; border-radius: 3px; }
p, li, dd, code { overflow-wrap: anywhere; }
.sub { color: var(--sub); }
.scroll { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; }
th, td { text-align: left; vertical-align: top; padding: .6rem 1rem .6rem 0;
  border-bottom: 1px solid var(--line); }
th { color: var(--sub); font-weight: 400; font-size: .875rem; }
.status, .number { white-space: nowrap; }
.status { font-weight: 700; }
.done { color: var(--good); } .blocked, .limit, .interrupted { color: var(--wait); }
.failed, .timeout { color: var(--bad); }
section.issue { border-top: 1px solid var(--line); margin-top: 3rem; }
section.issue h2 { margin-top: 1.5rem; }
details { margin-top: 1rem; }
summary { cursor: pointer; color: var(--sub); }
dl { display: grid; grid-template-columns: max-content 1fr; gap: .4rem 1rem; }
dt { color: var(--sub); } dd { margin: 0; }
"""


def inline(text):
    """Escape text, then turn `code` and URLs into markup."""
    parts = re.split(r"(`[^`\n]+`)", str(text))
    for i, part in enumerate(parts):
        if i % 2:
            parts[i] = f"<code>{escape(part[1:-1])}</code>"
        else:
            parts[i] = re.sub(r"https?://[\w./?=&;%#~:@+,-]*[\w/]",
                              lambda m: f'<a href="{m[0]}">{m[0]}</a>', escape(part))
    return "".join(parts)


def paragraphs(text):
    return "".join(f"<p>{inline(p)}</p>" for p in str(text).split("\n\n") if p.strip())


def bullets(items):
    return "<ul>" + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ul>"


def titled(title, items):
    return f"<h3>{title}</h3>{bullets(items)}" if items else ""


def status_label(status):
    return f'<span class="status {status}">{STATUS_LABELS[status]}</span>'


def output_link(entry):
    if entry["proposal"]:
        return f'<a href="{escape(entry["proposal"])}">案を開く</a>'
    pr = entry["pr"]
    if not pr:
        return "なし"
    draft = "（ドラフト）" if pr["isDraft"] else ""
    return f'<a href="{escape(pr["url"])}">PR #{pr["number"]}</a>{draft}'


def overview(entries):
    rows = "".join(
        f'<tr><td>{status_label(e["status"])}</td>'
        f'<td><a href="#issue-{e["number"]}">#{e["number"]} {escape(e["title"])}</a></td>'
        f'<td class="number">{output_link(e)}</td>'
        f'<td class="number">{e["minutes"]}分</td></tr>' for e in entries)
    return ('<h2>結果の一覧</h2><div class="scroll"><table><thead><tr><th>結果</th><th>issue</th>'
            f"<th>成果物</th><th>時間</th></tr></thead><tbody>{rows}</tbody></table></div>")


def needs_user(entries):
    waiting = [e for e in entries if e["needs_user"]]
    if not waiting:
        return ""
    return "<h2>あなたの判断・作業が必要なこと</h2>" + "".join(
        f'<h3><a href="#issue-{e["number"]}">#{e["number"]} {escape(e["title"])}</a></h3>'
        + bullets(e["needs_user"]) for e in waiting)


def issue_section(entry):
    facts = "".join(f"<dt>{name}</dt><dd>{inline(value)}</dd>" for name, value in entry["facts"])
    return (
        f'<section class="issue" id="issue-{entry["number"]}" data-status="{entry["status"]}">'
        f'<h2>#{entry["number"]} {escape(entry["title"])}</h2>'
        f'<p>{status_label(entry["status"])} <span class="sub">成果物: {output_link(entry)}'
        f' / {entry["minutes"]}分</span></p>'
        + paragraphs(entry["summary"])
        + titled("夜の間に決めたこと", entry["decisions"])
        + titled("確認していないこと", entry["unchecked"])
        + titled("残っているコンテナ", entry["containers"])
        + f"<details><summary>コミットと作業場所</summary>{titled('コミット', entry['commits'])}"
          f"<dl>{facts}</dl></details></section>")


def render(project, started, planned, skipped, entries, ended):
    """Return the page. ended is None while the run is still going."""
    finished = {e["number"] for e in entries}
    waiting = [f"#{i['number']} {i['title']}" for i in planned if i["number"] not in finished]
    state = f"{started} 開始 / " + (ended or "実行中、または途中で強制終了")
    return (
        '<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>夜間実行の報告: {escape(project)}</title><style>{STYLE}</style></head><body><main>"
        f'<h1>夜間実行の報告: {escape(project)}</h1><p class="sub">{escape(state)}</p>'
        + needs_user(entries)
        + (overview(entries) if entries else "")
        + (f"<h2>終わっていない issue</h2>{bullets(waiting)}" if waiting else "")
        + ("<h2>対象外にした issue</h2>"
           + bullets(f"#{i['number']} {i['title']}: {reason}" for i, reason in skipped)
           if skipped else "")
        + "".join(map(issue_section, entries))
        + "</main></body></html>\n")
