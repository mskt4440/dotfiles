<!-- Update when:
     - dot_claude/ 配下の構成 (settings.json / hooks / rules / statusline.sh / CLAUDE.md) を変更したとき
     - permissions / hooks / plugin / memory の運用方針を変えたとき
     - skill の取得方式を変えたとき (詳細は external-skills.md) -->

# Claude Code Harness Notes

`~/.claude/` 配下の設定と拡張ポイントの人間向けリファレンス。
agent の振る舞いを規定するルールは [dot_claude/rules/]( ../dot_claude/rules/ ) を参照。

職場 Mac の chezmoi source から、社内向けの設定（AIM、社内 MCP、社内 skill、role ファイルなど）を除いて取り込んだ。

## ルールの責務境界

| 場所 | 責務 |
|---|---|
| `~/.claude/CLAUDE.md` | すべての repository で読み込む個人向け entrypoint |
| `~/.claude/rules/*.md` | 継続的な行動規範と、`paths:` で限定するファイル種別固有の規範 |
| repository root `AGENTS.md` | Claude Code と Codex で共有する project contract |
| repository root `CLAUDE.md` | `@AGENTS.md` を読み込む Claude Code 向け bridge |
| skill | 条件付きで使う手順、参照資料、scripts |
| `settings.json` / permissions / hooks | runtime 設定と、モデルの遵守に依存させない機械的な拒否 |
| `docs/claude.md` | 人間向けの構成説明、検証方法、既知の制約 |

文章による指示は advisory であり、拒否を保証しない。
default branch の保護や Terraform の変更操作など、失敗時の影響が大きい境界は hook で強制する。

## ファイル配置

| chezmoi source | 実体 (`~/.claude/`) |
|---|---|
| `dot_claude/CLAUDE.md` | `CLAUDE.md` |
| `dot_claude/settings.json` | `settings.json` |
| `dot_claude/rules/*.md` | `rules/*.md` |
| `dot_claude/statusline.sh` | `statusline.sh` |
| `dot_claude/hooks/executable_auto-fmt.sh` | `hooks/auto-fmt.sh` (実行ビット付与) |
| `dot_local/bin/executable_*-guard` | `~/.local/bin/*-guard` (実行ビット付与) |

`dot_claude/` 直下が `~/.claude/` のルートに対応する。
`dot_claude/dot_claude/` のように二重に書かない。

`settings.json` はテンプレートにしていない。
`git-guard` は `dot_claude/settings.json` を自身の登録ファイルとして Edit と Write から保護するため、`.tmpl` を付けるとこの保護が外れる。
変更は operator が手で編集する。

## settings.json

### env

Bedrock 経由で Claude を使うための変数を置く。
`AWS_PROFILE` を `env` に置くと hook の process 環境にも入る。
`terraform-guard` の AWS Emulator 向けの例外は、この変数を `env -u AWS_PROFILE` で外した呼び出しだけを許可する（[agent-hooks.md](agent-hooks.md)）。

### permissions

`permissions.allow` は定義しない。
allow に一致した tool call は auto mode の reviewer を通らないため、審査を迂回する経路になる。
`defaultMode` は `auto` で、常時拒否する操作は `permissions.deny` と `PreToolUse` の deny hook で表現する。
`permissions.deny` は `.env` と `secrets/**` の Read を拒否する。

hook の `ask` は auto mode の reviewer に再審議されて人間には届かないため、guard の hook は `deny` だけを返す。

### autoMemoryEnabled

`false` にしている。
auto-memory には保存前のレビュー、有効期限、読み取り専用のモードがなく、誤った記憶に事後でしか気付けないためである。
特定の repository だけで使う場合は、その repository の `.claude/settings.json` に `"autoMemoryEnabled": true` を置く。

公式資料：

https://code.claude.com/docs/en/memory

### 末尾の改行

Claude Code が `~/.claude/settings.json` を書き直すと、末尾の改行がないファイルになる。
source 側も末尾の改行なしで保存し、`chezmoi status` の差分を避ける。

## Hooks

hook は常時禁止する安全境界と、permission 判定を伴わない連携の 2 種に限定する。
各 hook の拒否範囲と失敗時の挙動は [agent-hooks.md](agent-hooks.md) を契約とする。

| hook | event | matcher | 作用 |
|---|---|---|---|
| `git-guard` | `PreToolUse` | `Edit\|Write\|MultiEdit\|NotebookEdit\|Bash` | default branch への直接変更、Git の状態を失う command、guard 自体の変更を拒否 |
| `package-management-guard` | `PreToolUse` | `Bash` | system runtime と global CLI への導入、`brew` と `mise` による host tool の導入と削除を拒否 |
| `terraform-guard` | `PreToolUse` | `Bash` | AWS Emulator 向けを除く `terraform apply` と `terraform destroy` を拒否 |
| `auto-fmt.sh` | `PostToolUse` | `Edit\|Write` | 編集済みファイルを対応する formatter で整形 |

`package-management-guard` が `mise install` を拒否するため、`private_dot_config/mise/config.toml` に追加したツールの導入は operator が行う。

### Hook 追加時の手順

1. 通常の auto mode の審査では代替できない常時禁止操作か、permission 判定を伴わない連携かを確認する
2. Claude Code 固有なら `dot_claude/hooks/executable_<name>`、Codex と共有するなら `dot_local/bin/executable_<name>` を作成する
3. `dot_claude/settings.json` の `hooks.<EVENT>[]` に登録する（operator が編集する）
4. 拒否側と通過側を `tests/<name>/` の fixture で検証し、`jq -e . dot_claude/settings.json` で JSON を検証する
5. `chezmoi diff` を確認してから `chezmoi apply` で反映する
6. 既存 session では `/hooks` を開いて reload するか、新規 session を起動する

## Plugin

`enabledPlugins` と `extraKnownMarketplaces` を正とする。
`extraKnownMarketplaces` のキーは `claude plugin install <plugin>@<marketplace>` の `<marketplace>` と一致させる。

`enabledPlugins` は install 済み plugin の有効と無効を切り替えるだけで、install はしない。
新しいマシンでは `chezmoi apply` の後に、次のコマンドが出力する `claude plugin` のコマンドを実行する。

```bash
jq -r '(.extraKnownMarketplaces | to_entries[] | select(.value.source.source == "github") | "claude plugin marketplace add \(.value.source.repo)"), (.enabledPlugins | to_entries[] | select(.value) | .key | "claude plugin install \(.)")' ~/.claude/settings.json
```

yomiyasu は plugin で入れるため、skill 名は `yomiyasu:yomiyasu` になる。

## Skill

skill は apm で `~/.claude/skills/` と `~/.agents/skills/` に配備する。
取得元と更新手順は [external-skills.md](external-skills.md) を参照。

## トラブルシュート

### hook が動かない

1. `jq . ~/.claude/settings.json` で JSON が有効か確認する（JSON が不正だと設定全体が無効になり、エラーは UI に出ない）
2. `~/.local/bin/<name>` と `~/.claude/hooks/auto-fmt.sh` が存在し、実行ビットがあるか確認する
3. payload をパイプで渡して hook を直接実行する
4. `/hooks` を開いて reload するか、新規 session を起動する
5. 詳細ログは `claude --debug` で確認する

### chezmoi apply で TTY エラー

対象ファイルが手で変更されていると、chezmoi が確認プロンプトを出そうとして `could not open a new TTY` で失敗する。
`chezmoi diff <path>` で差分を確認し、意図どおりなら `chezmoi apply --force <path>` で上書きする。
手元の変更を残す場合は、source 側へ手で反映する。
