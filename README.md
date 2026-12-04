# dotfiles

[![setup](https://github.com/TsunoKento/dotfiles/actions/workflows/setup.yml/badge.svg)](https://github.com/TsunoKento/dotfiles/actions/workflows/setup.yml)

Apple Silicon の Mac (Homebrew が `/opt/homebrew`) が前提。

## セットアップ

```sh
git clone https://github.com/TsunoKento/dotfiles.git ~/dotfiles
cd ~/dotfiles
./bootstrap.sh
```

`bootstrap.sh` は Homebrew (無ければ)、[Brewfile](Brewfile) のツール、Claude Code を入れてから、
`install.sh` で [symlinks.conf](symlinks.conf) のシンボリックリンクを張る。何度実行してもよい。
リンク先に既にあったファイルは `~/.dotbackup/<日時>/` に退避する。

- `./install.sh`: リンクだけ張り直す
- `./uninstall.sh`: リンクを外す (退避したファイルは戻さない)
- `./test/verify.sh`: セットアップできたかを確かめる

CI でも macOS ランナーで `bootstrap.sh` → `test/verify.sh` を実行している (main への push と PR、手動実行)。

## 入れているもの

[Brewfile](Brewfile) のほかに、

- Claude Code (ネイティブインストーラ)
- zsh (macOS 標準)
