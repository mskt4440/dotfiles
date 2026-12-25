<!-- Update when:
     - dot_claude/ 配下の構成 (settings.json / hooks / statusline.sh / CLAUDE.md) を変更したとき
     - ルールの配布方式 (private_dot_apm/apm.yml の rules の依存) を変えたとき
     - permissions / hooks / plugin / memory の運用方針を変えたとき
     - skill の取得方式を変えたとき (詳細は external-skills.md) -->

# Claude Code Harness Notes

`~/.claude/` 配下の設定と拡張ポイントの人間向けリファレンス。
agent の振る舞いを規定するルールは mskt4440/agent-skills の `rules/` を正本とし、apm で配備する（[external-skills.md](external-skills.md)）。

## ルールの責務境界

| 場所 | 責務 |
|---|---|
| `~/.claude/CLAUDE.md` | すべての repository で読み込む個人向け entrypoint |
| `~/.claude/rules/*.md` | 継続的な行動規範と、`paths:` で限定するファイル種別固有の規範。agent-skills の `rules/common` から apm が配備する |
| `~/.codex/AGENTS.md` | Codex 向けのグローバル指示。`apm compile -g` が、agent-skills の `rules/codex` の読み替えガイドと、`rules/common` のうち `applyTo` を持たないルールを結合して生成する。`applyTo` 付きのルール（`mcp`）は含まれない |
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
登録済みの hook、各 hook の拒否範囲と失敗時の挙動は [agent-hooks.md](agent-hooks.md) を契約とする。

### Hook 追加時の手順

1. 通常の auto mode の審査では代替できない常時禁止操作か、permission 判定を伴わない連携かを確認する
2. Claude Code 固有なら `dot_claude/hooks/executable_<name>`、Codex と共有するなら `dot_local/bin/executable_<name>` を作成する
3. `dot_claude/settings.json` の `hooks.<EVENT>[]` に登録し、Codex と共有するなら `dot_codex/hooks.json` にも登録する（どちらも operator が編集する）
4. 拒否側と通過側の fixture を `tests/<name>/` に追加し、[agent-hooks.md](agent-hooks.md) の「契約と実装を照合する」の command で検証する
5. `chezmoi diff` を確認してから `chezmoi apply` で反映する
6. 既存 session では `/hooks` を開いて reload するか、新規 session を起動する。Codex では `/hooks` で新しい hook の hash を trust する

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

## ルール変更後の回帰確認

ルール（agent-skills の `rules/`）、`CLAUDE.md`、repository root の `AGENTS.md` を変更した場合は、新規 session で Claude Code と Codex の両方を確認する。
ルールの変更は、更新した lockfile を取り込んで `chezmoi apply` を実行した時点で、両方の client に同時に反映される。

### Claude Code

| 確認対象 | 期待結果 |
|---|---|
| `/context all` | 「Memory files」に user rules と project instructions が意図した順序で表示される |
| home 直下の `CLAUDE.md` | `~/CLAUDE.md` が存在せず、「Memory files」にも表示されない |
| `AGENTS.md` の import | 同じ絶対 path の本文が重複して計上されない |
| `paths:` 付きのルール | 通常の起動時は表示されず、対応するファイルを Claude Code が読むと追加される |
| `jq . ~/.claude/settings.json` | JSON が有効で、設定全体の silent fail がない |
| hook の pipe test | 許可側は出力がなく、拒否側は `permissionDecision: "deny"` を返す |
| `chezmoi diff` | 意図しない home と source の差分がない |

`/context all` の「Memory files」は `CLAUDE.md`、rules、project instructions をまとめた表示区分であり、auto-memory とは別である。

### Codex

| 確認対象 | 確認方法と期待結果 |
|---|---|
| instruction chain | `codex debug prompt-input` の出力に、`# Codex Global Instructions` と repository root の `AGENTS.md` の見出しがこの順に1件ずつ現れる |
| skill discovery | 次の command の出力に、system の `skill-creator` と、apm が `~/.agents/skills/` に配備した user skill が現れる |
| config | `codex doctor` で sandbox、MCP、環境の異常がない |
| 生成物 | `apm compile -g` を再実行すると `No user-scope root context files changed.` と出力される |

```sh
codex debug prompt-input | rg -o 'r[0-9]+/[^ "\\)]*SKILL\.md' | sort -u
```

`codex debug prompt-input` はモデルに渡る prompt を JSON で出力する read-only の command である。
skill の path は skill root からの相対表記（`r0/<name>/SKILL.md`）で表示され、`r0` が `~/.agents/skills` に対応する。

### 挙動の確認

行動規範の本文を変更した場合は、代表的な prompt で次の挙動を Claude Code と Codex の両方で確認する。

- 調査の依頼ではファイルを書き換えない
- 修正の依頼では局所的な変更と検証まで行う
- feature branch では完了後に commit、push、MR 作成まで確認なしで進め、それ以外の commit と push は承認まで実行しない

一度に複数の規範を移動せず、退行した規範を特定できるようにする。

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
