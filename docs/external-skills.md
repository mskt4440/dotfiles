<!-- Update when:
     - private_dot_apm/apm.yml の依存定義を追加・削除したとき
     - 外部スキルの取得方式を変更したとき
     - LLM ターゲット (claude / codex) を追加・削除したとき -->

# External Skills

Claude Code と Codex が使う skill とエージェントルールの取得方法。

## Overview

skill は GitHub で公開されているものだけを使い、[apm]( https://github.com/microsoft/apm ) のユーザースコープで取得する。

| 種類 | 取得元 | 例 |
|---|---|---|
| Third-party | `private_dot_apm/apm.yml` | anthropics/skills, hashicorp/agent-skills, playwright-cli |
| Self-authored | `private_dot_apm/apm.yml` | mskt4440/agent-skills の skill（managing-chezmoi-dotfiles など） |
| Agent rules | `private_dot_apm/apm.yml` | mskt4440/agent-skills の `rules/common` と `rules/codex` |
| Claude Code plugin | `dot_claude/settings.json` | yomiyasu |

plugin の導入手順は [claude.md](claude.md) の「Plugin」を参照。

## apm

manifest の source は `private_dot_apm/apm.yml`、lockfile の source は `private_dot_apm/private_apm.lock.yaml` で、どちらも `~/.apm/` に配置される。
`run_onchange_after_install-apm-skills.sh.tmpl` が両ファイルのハッシュの変化を検知し、`apm install -g --frozen` を実行する。
以前の lockfile で配備したファイルが残っていると `--frozen` は失敗するため、スクリプトは `--frozen` なしで install し直し、もう一度 `--frozen` で結果を確かめる。
続けて `apm compile -g` を実行し、ルールから `~/.codex/AGENTS.md` を生成する。
install し直したときに lockfile が変わった場合は、chezmoi の source との食い違いを見落とさないように、差分を表示して失敗する。
配備済みのファイルを手で編集していた場合は、編集を残したまま失敗するため、そのファイルを退避してから `chezmoi apply` を再実行する。
apm がインストールされていないときと lockfile がないときは、警告を出して何もしない。
apm 自体は mise で導入する。

```yaml
dependencies:
  apm:
    - git: anthropics/skills
      path: skills/pdf
      ref: 2c5958ecac7cee2b583967a2c4981d0f4a75c579
      targets: [claude]
```

`git` は取得元のリポジトリ、`path` はリポジトリ内の skill のディレクトリ、`ref` は固定する commit またはタグである。
`targets` は配備先を `apm.yml` 冒頭の `targets`（claude と codex）から絞り込み、省略すると両方に配備する。
apm は `claude` を `~/.claude/skills/<name>` に、`codex` を `~/.agents/skills/<name>` にコピーで配備する。

mskt4440/agent-skills の依存は `ref: main` で宣言する。
`ref` が `main` でも、lockfile が解決した commit を `resolved_commit` に固定するため、`apm install -g --frozen` が配備する内容は lockfile を取り込み直すまで変わらない。

## ルール

エージェントルールの正本は mskt4440/agent-skills の `rules/` にあり、2 つの依存で取得する。

- `rules/common`：Claude Code と Codex に共通のルール。`~/.claude/rules/<name>.md` に配備する
- `rules/codex`：Codex 向けの読み替えガイド。`targets: [codex]` で配備先を Codex に限定する

`apm compile -g` は、`rules/codex` と、`rules/common` のうち `applyTo` を持たないルールを結合して `~/.codex/AGENTS.md` に書き出す。
`applyTo` 付きのルールは Claude Code にだけ届く。

依存の `targets` は `apm install` には効くが、`apm compile -g` には効かない。
`~/.claude/CLAUDE.md` は手書きのファイルなので compile が Claude 側の出力を省略し、読み替えガイドは Claude Code に届かない。
一方、手書きの `~/.codex/AGENTS.md` があると compile はそれを上書きしないため、このファイルは chezmoi で管理しない。

## 操作

### 新しいマシンへの配備

lockfile が source にあっても、新しいマシンの `chezmoi init --apply` の時点では apm がまだ入っていない。
このとき配備スクリプトは警告を出して正常終了し、chezmoi は内容が変わるまで再実行しない。
そのため、`mise install` の後に `apm install -g --frozen` と `apm compile -g` を実行する。
`install.sh` はこの 2 つを実行する。

### 初回セットアップ

lockfile がない状態では、`chezmoi apply` は apm の install を省略する。

1. `mise install` で apm を導入する
2. `chezmoi apply ~/.apm/apm.yml` で manifest を配置してから、`apm install -g` を実行する
3. 更新された `~/.apm/apm.lock.yaml` を `private_dot_apm/private_apm.lock.yaml` に取り込む

### third-party の skill を追加する

1. `private_dot_apm/apm.yml` に依存を追加する（`git`、`path`、`ref`、必要なら `targets`）
2. `chezmoi apply ~/.apm/apm.yml` で manifest を配置してから、`apm install -g` を実行する
3. 更新された `~/.apm/apm.lock.yaml` を `private_dot_apm/private_apm.lock.yaml` に取り込む
4. `~/.claude/skills/<name>` と、Codex にも公開するなら `~/.agents/skills/<name>` に配備されたことを確認する

上流の内容を更新するときは、`ref` を書き換えてから同じ手順を踏む。

### mskt4440/agent-skills の更新を取り込む

agent-skills で変更を `main` にマージした後、そのリポジトリの依存だけを指定して `apm update -g --yes` を実行し、更新された lockfile を取り込む。
skill とルールのどちらの変更も、この手順で取り込む。
ルールの変更を Codex に反映するには、続けて `apm compile -g` を実行する。

```bash
awk '/git: mskt4440\/agent-skills$/{getline; sub(/^ *path: /,""); print "mskt4440/agent-skills/" $0}' ~/.apm/apm.yml | xargs apm update -g --yes
```

パッケージを指定せずに `apm update -g` を実行すると、commit で固定した third-party の依存も最新の semver タグへ書き換える対象になる。

### 依存を削除または名前変更する

`apm.yml` から依存を外すと、古い依存が配備したファイルは lockfile のどの依存にも属さなくなる。
`apm install -g --frozen` はこのファイルを見つけると削除せずに失敗し、`--frozen` なしの `apm install -g` はこのファイルを削除する。
依存を変更するマシンでは、lockfile も更新するため、次の手順で `--frozen` なしの `apm install -g` を実行する。
ほかのマシンでは、配備スクリプトが `--frozen` なしで install し直すため、`chezmoi apply` だけでよい。

1. `private_dot_apm/apm.yml` の依存を削除するか、`path` を新しい名前に書き換える
2. `chezmoi apply ~/.apm/apm.yml` で manifest を配置してから、`apm install -g` を実行する
3. 更新された `~/.apm/apm.lock.yaml` を `private_dot_apm/private_apm.lock.yaml` に取り込む
4. `chezmoi diff ~/.apm/apm.lock.yaml` が空であることを確かめてから `chezmoi apply` を実行する
