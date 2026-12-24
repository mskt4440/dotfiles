# dotfiles

自宅 Mac（Mac mini）と Linux（Amazon Linux）向けの dotfiles。[chezmoi](https://www.chezmoi.io/) で管理する。
職場 Mac の dotfiles から必要なものだけを選んで取り込んだもので、職場専用の設定は含まない。
Claude Code の設定と skill は、GitHub で公開されているものと汎用的なものだけを取り込んでいる。

## 内容

| source | 配置先 | 備考 |
|---|---|---|
| `dot_zshrc.tmpl` | `~/.zshrc` | p10k instant prompt、mise 有効化、fzf、sheldon 読み込み |
| `dot_zprofile.tmpl` | `~/.zprofile` | Homebrew shellenv（macOS のみ。Linux では空） |
| `dot_zshenv` | `~/.zshenv` | `LANG` と、mise の shims を PATH の先頭に置く設定（非対話の zsh にも効かせるため） |
| `dot_bashrc.tmpl` | `~/.bashrc` | |
| `dot_p10k.zsh` | `~/.p10k.zsh` | Powerlevel10k の設定。テーマ本体は sheldon 経由で読み込む |
| `dot_tmux.conf.tmpl` | `~/.tmux.conf` | コピーと貼り付けは、macOS では pbcopy / pbpaste を使い、Linux では tmux のバッファを使う（コピーは OSC 52 で端末のクリップボードにも送る） |
| `dot_gitconfig.tmpl` | `~/.gitconfig` | GitHub は HTTPS のみ。認証は `gh auth git-credential`（clone/fetch/push 共通）。gh のパスはホームディレクトリから生成する |
| `dot_Brewfile` | `~/.Brewfile` | Homebrew の formula / cask。macOS 専用ツール（sheldon 等）とフォント。Linux では配置しない |
| `private_dot_config/mise/config.toml` | `~/.config/mise/config.toml` | CLI ツールの定義（fzf、eza、zoxide、gh、ghq、git-wt、jq、neovim、gcloud 等）。sheldon は Linux のみ、session-manager-plugin は macOS のみ |
| `private_dot_config/sheldon/plugins.toml` | `~/.config/sheldon/plugins.toml` | zsh プラグイン（powerlevel10k、fzf-tab、autosuggestions 等） |
| `private_dot_config/nvim/` | `~/.config/nvim/` | LazyVim starter の構成をそのまま使う。プラグインは初回起動時に lazy.nvim が取得する |
| `private_dot_config/git/ignore` | `~/.config/git/ignore` | グローバル gitignore |
| `dot_local/bin/fzf-widgets.sh` | `~/.local/bin/fzf-widgets.sh` | fzf の Rex フローティングパネル連携、Ctrl-G（ghq 選択）、Ctrl-W（worktree 選択） |
| `.chezmoiexternal.toml.tmpl` | `~/.local/bin/fzf-git.sh` | fzf-git.sh を GitHub main から取得（168時間ごとに再取得）。Ctrl-G → B でブランチ選択 |
| `.chezmoi.toml.tmpl` | `~/.config/chezmoi/chezmoi.toml` | chezmoi 自体の設定。apply 等で source が変わったら自動 commit / push する |
| `dot_claude/` | `~/.claude/` | Claude Code の settings.json、rules、statusline、auto-fmt hook。詳細は `docs/claude.md` |
| `dot_codex/AGENTS.md.tmpl` | `~/.codex/AGENTS.md` | Codex のグローバル指示。`dot_claude/rules/` のルールを結合して生成する。詳細は `docs/claude.md` |
| `dot_local/bin/executable_*-guard` | `~/.local/bin/*-guard` | Claude Code の `PreToolUse` hook（git-guard、package-management-guard、terraform-guard）。契約は `docs/agent-hooks.md` |
| `private_dot_apm/` | `~/.apm/` | apm の manifest と lockfile。Claude Code と Codex の skill を GitHub から取得する。詳細は `docs/external-skills.md` |
| `run_onchange_after_install-apm-skills.sh.tmpl` | （実行のみ） | manifest か lockfile が変わったときに `apm install -g --frozen` を実行する |
| `docs/rex.md` | （配置しない） | Rex の手作業設定のメモ。今後の修正時に参照する |
| `docs/claude.md` ほか | （配置しない） | Claude Code の設定、hook の契約、skill の取得方法 |
| `tests/` | （配置しない） | hook の fixture |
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

- Homebrew が入っていること。sheldon は macOS では Homebrew で入れる（mise 側の sheldon は Linux 専用）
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
- skill の初回セットアップは、`mise install` で apm を入れた後に `apm install -g` を実行し、生成された `~/.apm/apm.lock.yaml` を `private_dot_apm/private_apm.lock.yaml` に取り込む（`docs/external-skills.md`）
- Claude Code の plugin は `chezmoi apply` の後に `claude plugin install` で入れる（`docs/claude.md`）
