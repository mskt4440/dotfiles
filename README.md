# dotfiles

自宅 Mac（Mac mini）と Linux（Amazon Linux）向けの dotfiles。[chezmoi](https://www.chezmoi.io/) で管理する。
職場 Mac の dotfiles から必要なものだけを選んで取り込んだもので、AI エージェント関連と職場専用の設定は含まない。

## 内容

| source | 配置先 | 備考 |
|---|---|---|
| `dot_zshrc.tmpl` | `~/.zshrc` | p10k instant prompt、mise 有効化、fzf、sheldon 読み込み |
| `dot_zprofile.tmpl` | `~/.zprofile` | Homebrew shellenv（macOS のみ。Linux では空） |
| `dot_zshenv` | `~/.zshenv` | `LANG` のみ |
| `dot_bashrc.tmpl` | `~/.bashrc` | |
| `dot_p10k.zsh` | `~/.p10k.zsh` | Powerlevel10k の設定。テーマ本体は sheldon 経由で読み込む |
| `dot_tmux.conf.tmpl` | `~/.tmux.conf` | コピーと貼り付けは、macOS では pbcopy / pbpaste を使い、Linux では tmux のバッファを使う（コピーは OSC 52 で端末のクリップボードにも送る） |
| `dot_gitconfig.tmpl` | `~/.gitconfig` | GitHub は HTTPS のみ。認証は `gh auth git-credential`（clone/fetch/push 共通）。gh のパスはホームディレクトリから生成する |
| `dot_Brewfile` | `~/.Brewfile` | Homebrew の formula / cask。macOS 専用ツール（sheldon、macism 等）とフォント |
| `dot_homebrew/private_trust.json` | `~/.homebrew/trust.json` | macism の tap（laishulu/homebrew）の trust |
| `private_dot_config/mise/config.toml` | `~/.config/mise/config.toml` | CLI ツールの定義（fzf、eza、zoxide、gh、ghq、git-wt、jq、neovim、gcloud 等）。sheldon は Linux のみ、session-manager-plugin は macOS のみ |
| `private_dot_config/sheldon/plugins.toml` | `~/.config/sheldon/plugins.toml` | zsh プラグイン（powerlevel10k、fzf-tab、autosuggestions 等） |
| `private_dot_config/nvim/init.lua` | `~/.config/nvim/init.lua` | macism による IME 自動切り替えを含む |
| `private_dot_config/git/ignore` | `~/.config/git/ignore` | グローバル gitignore |
| `dot_local/bin/fzf-widgets.sh` | `~/.local/bin/fzf-widgets.sh` | fzf の Rex フローティングパネル連携、Ctrl-G（ghq 選択）、Ctrl-W（worktree 選択） |
| `.chezmoiexternal.toml.tmpl` | `~/.local/bin/fzf-git.sh` | fzf-git.sh を GitHub main から取得（168時間ごとに再取得）。Ctrl-G → B でブランチ選択 |
| `.chezmoi.toml.tmpl` | `~/.config/chezmoi/chezmoi.toml` | chezmoi 自体の設定。apply 等で source が変わったら自動 commit / push する |
| `docs/rex.md` | （配置しない） | Rex の手作業設定のメモ。今後の修正時に参照する |
| `AGENTS.md` / `CLAUDE.md` | （配置しない） | AI エージェント向けの作業規約。このリポジトリが chezmoi の source でない clone での扱いも定める |

## セットアップ

`install.sh` が macOS / Linux 両対応で、mise の導入から配置までを行う。事前の clone は不要で、chezmoi が標準の source 場所（`~/.local/share/chezmoi`）へ取得する。

```sh
curl -fsSL https://raw.githubusercontent.com/mskt4440/dotfiles/main/install.sh | sh
exec zsh
```

手でやる場合は次の通り。

macOS では、chezmoi 自体も mise で入れる前提のため、まず Homebrew で mise だけを入れる。

```sh
brew install mise
mise use -g chezmoi@latest gh@latest
gh auth login
chezmoi init --apply https://github.com/mskt4440/dotfiles.git
mise install python
mise install
brew bundle --global
sheldon lock
exec zsh
```

前提:

- Homebrew が入っていること。sheldon と macism は macOS では Homebrew で入れる（mise 側の sheldon は Linux 専用）
- remote は HTTPS（`https://github.com/mskt4440/dotfiles.git`）で、chezmoi の autoPush も gh の credential helper 経由で認証する。SSH 鍵は使わない

Linux では Homebrew を使わず、mise は公式インストーラ、sheldon も mise で入れる。node が要求する libatomic が無い最小イメージでは先に入れる。gcloud のインストールが python を使うため、python を先に入れる。

```sh
sudo dnf install -y libatomic
curl -fsSL https://mise.run | sh
export PATH="$HOME/.local/bin:$PATH"
mise use -g chezmoi@latest gh@latest
gh auth login
chezmoi init --apply https://github.com/mskt4440/dotfiles.git
mise install python
mise install
sheldon lock
exec zsh
```

## 運用メモ

- ツールの導入は mise（CLI 全般）と Homebrew（cask と macOS 専用 formula）に分ける
- 日々の更新は `mise run update`（Homebrew と mise ツールの更新）
- `~/.p10k.zsh` は設定値のみで、テーマ本体の読み込みは sheldon の `plugins.toml` が担う。プロンプトが出ない場合は sheldon のインストールと `sheldon lock` を確認する
- AI エージェント関連（Claude Code / Codex の設定、guard スクリプト等）は、この Mac でローカルにエージェントを動かすようになったら取り込む
