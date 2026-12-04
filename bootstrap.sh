#!/usr/bin/env zsh
set -euo pipefail

# =============================================================================
# 設定
# =============================================================================
DOTFILES_DIR="$(cd "$(dirname "$0")" && pwd)"
# .zprofile と同じく Apple Silicon の配置を前提にする
BREW="/opt/homebrew/bin/brew"

# =============================================================================
# メイン
# =============================================================================
if [[ ! -x "$BREW" ]]; then
	echo "Homebrew が見つかりませんでしたのでインストールします"
	/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
fi
eval "$("$BREW" shellenv)"

# --no-upgrade: Brewfile に足したものを入れるために再実行したとき、
# 入っている他のツールまで勝手にアップグレードしないようにする
brew bundle install --file="${DOTFILES_DIR}/Brewfile" --no-upgrade

if [[ ! -x "$HOME/.local/bin/claude" ]]; then
	echo "Claude Code が見つかりませんでしたのでインストールします"
	curl -fsSL https://claude.ai/install.sh | bash
fi

"${DOTFILES_DIR}/install.sh"
