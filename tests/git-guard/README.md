# git-guard verification suites

`dot_local/bin/executable_git-guard`（deploy先`~/.local/bin/git-guard`）の回帰網。
source-only（`.chezmoiignore` 済み）なので home には配布されない。

各スクリプトは引数なしでインストール済み hook を、引数を渡せばその候補実装を検査する。

```sh
python3 selftest.py                           # インストール済みhook
python3 selftest.py /tmp/git-guard.new        # 候補実装
python3 command-selftest.py                   # 危険操作の分類
python3 remote-delete-selftest.py             # merge済みremote branchの削除
python3 claim-check.py                        # git.mdの主張との照合
```

`.py`を付けると編集のたびに`auto-fmt`が変更していない行まで整形するため、候補ファイルの名前には拡張子を付けない。
hookを変更する際は候補ファイルに対して全スイートを通し、差分承認後に`chezmoi apply ~/.local/bin/git-guard`で配備する。
配備後はインストール済みhookに対して同じsuiteを実行する。
hook本体は`GUARD_OWN_FILES`に含まれるため、配備後のagentは直接編集できない。

## 検査範囲

hookはagentの誤操作を防ぐためのものであり、意図的な回避は検査対象にしない。
`sh -c`、`eval`、`xargs`、command substitution、Git alias、動的なcommand名を経由する形はテストに含めない。
判断の経緯は`docs/git-hooks.md`の「Parsing And Limits」に記録している。

## スイート一覧

| ファイル | 検査対象 |
|---|---|
| `selftest.py` | default branch上のcommit・merge・push・編集の拒否、feature branch上の許可、`cd`と`-C`による対象解決、除外keyの読み取りと書き込み、Claudeの編集経路とCodexの`apply_patch`経路、default branch上のignored pathの編集の許可と編集の拒否理由 |
| `command-selftest.py` | 作業内容、ref、復旧情報、remote refを失う操作と安全な対照操作、リダイレクトの除去、heredocとherestringの区別、実際のsessionで誤って拒否されたcommand、破壊的操作と除外key書き込みの拒否理由 |
| `remote-delete-selftest.py` | merge済みremote branchとlocal branchの削除の許可と、未merge、default branch、未fetch、同名tag、動的な名前の拒否、default branch上のmergeとcommitの拒否理由 |
| `claim-check.py` | `~/.claude/rules/git.md`がgit-guardについて述べる主張と実装の一致 |

すべての検査は一時ディレクトリに使い捨てリポジトリを作り、終了時に削除する。
実在のリポジトリには触れない。

## 期待される結果

```
selftest.py                  71 cases, 0 failed
command-selftest.py         156 cases, 0 failed
remote-delete-selftest.py    38 cases, 0 failed
claim-check.py               18 claims, 0 mismatched
```
