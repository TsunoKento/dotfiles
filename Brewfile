# bootstrap.sh が `brew bundle` で入れるもの。
# Claude Code はここに入れない: cask 版ではなくネイティブ版を前提にしている
# (自動更新、wezterm.lua のプロセス名判定) ため bootstrap.sh で入れる。

brew "git"
brew "gh"
brew "starship"
brew "neovim"
brew "ripgrep" # Telescope の live_grep
brew "go"
brew "node"
brew "php"
brew "glow"
brew "terminal-notifier" # Claude Code の Notification hook (hooks/notify.sh)

cask "wezterm"
cask "font-jetbrains-mono"

# nvim の LSP。brew の formula にしないのは、既存の Mac が go install / npm -g で
# 入れていて、formula にすると同じコマンドが二重に入る (npm 版とはリンクも衝突する) ため。
go "golang.org/x/tools/gopls"
npm "typescript"
npm "typescript-language-server"

npm "@playwright/cli" # playwright-cli skill
