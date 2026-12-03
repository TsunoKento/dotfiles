#!/usr/bin/env zsh
# bootstrap.sh / install.sh の後に、設定が実際に効いているかを確かめる。
set -uo pipefail

# =============================================================================
# 設定
# =============================================================================
DOTFILES_DIR="$(cd "$(dirname "$0")/.." && pwd)"

# Brewfile と bootstrap.sh で入れるコマンド
COMMANDS=(
	git gh starship nvim rg go node npm glow terminal-notifier wezterm
	claude gopls typescript-language-server tsc playwright-cli
)

failures=0

# =============================================================================
# 関数
# =============================================================================
pass() {
	echo "ok:   $1"
}

fail() {
	echo "FAIL: $1"
	(( ++failures ))
}

check_symlinks() {
	local src dst want
	while IFS=: read -r src dst; do
		[[ "$src" =~ ^# ]] && continue
		[[ -z "$src" ]] && continue

		dst=$(eval echo "$dst")
		want="${DOTFILES_DIR}/${src}"
		if [[ -L "$dst" && "${dst:A}" == "${want:A}" ]]; then
			pass "リンク $dst"
		else
			fail "リンク $dst が $want を指していない"
		fi
	done < "${DOTFILES_DIR}/symlinks.conf"
}

# 呼び出し元 (CI ランナーなど) の PATH を引き継ぐと .zprofile の設定漏れを見逃すので、
# 環境変数を空にして新しいターミナルを開いたときと同じ状態から起動する
login_zsh() {
	env -i HOME="$HOME" USER="$USER" TERM=xterm-256color zsh -lic "$@"
}

check_login_shell() {
	local errors
	errors=$(login_zsh true 2>&1 >/dev/null)
	if [[ -z "$errors" ]]; then
		pass "ログイン zsh がエラーなく起動する"
	else
		fail "ログイン zsh の起動時にエラーが出た:\n$errors"
	fi

	local name location
	login_zsh 'for c; do print -r -- "$c $(whence -p $c)"; done' zsh "${COMMANDS[@]}" 2>/dev/null |
		while read -r name location; do
			if [[ -n "$location" ]]; then
				pass "コマンド $name ($location)"
			else
				fail "コマンド $name が PATH 上に無い"
			fi
		done
}

check_nvim() {
	# 初回はここで lazy.nvim が自身とプラグインを clone する
	local first_run
	first_run=$(nvim --headless +qa 2>&1)

	local lua_check='
		local missing = {}
		for _, p in ipairs(require("lazy").plugins()) do
			if not vim.uv.fs_stat(p.dir) then table.insert(missing, p.name) end
		end
		if #missing > 0 then error("not installed: " .. table.concat(missing, ", ")) end
	'
	local output
	if output=$(nvim --headless \
		-c "lua ${lua_check//$'\n'/ }" \
		-c 'if v:errmsg != "" | cquit | endif' \
		-c 'qa' 2>&1) && [[ -z "$output" ]]; then
		pass "nvim がプラグイン込みでエラーなく起動する"
	else
		fail "nvim の起動でエラーが出た:\n$output\n--- 初回起動の出力 ---\n$first_run"
	fi
}

check_claude_settings() {
	local settings="$HOME/.claude/settings.json"
	if jq empty "$settings" 2>/dev/null; then
		pass "$settings が有効な JSON"
	else
		fail "$settings が有効な JSON ではない"
	fi
}

check_starship() {
	# starship は設定を読めなくても既定値で動き、終了コードは 0 のまま stderr に出すだけ
	local errors
	errors=$(starship print-config 2>&1 >/dev/null)
	if [[ -z "$errors" ]]; then
		pass "starship の設定が読める"
	else
		fail "starship の設定を読めない:\n$errors"
	fi
}

check_wezterm() {
	# wezterm は設定の評価に失敗すると何も出さずに既定の設定で動くので、
	# 設定を読まなかった場合と結果が同じかどうかで判定する
	if [[ "$(wezterm show-keys 2>&1)" != "$(wezterm --skip-config show-keys 2>&1)" ]]; then
		pass "wezterm の設定が読める"
	else
		fail "wezterm の設定を読めない (既定の設定で動いている)"
	fi
}

# =============================================================================
# メイン
# =============================================================================
check_symlinks
check_login_shell
check_nvim
check_claude_settings
check_starship
check_wezterm

echo
if (( failures > 0 )); then
	echo "${failures} 件の確認に失敗しました"
	exit 1
fi
echo "すべての確認に通りました"
