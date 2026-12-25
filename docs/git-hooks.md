<!-- Update when:
     - git-guard の拒否範囲、許可範囲、parser の範囲を変更したとき
     - git-guard の登録先や fixture を変更したとき -->

# Git Hook Responsibilities

Gitに関する検査のうち、agent clientがcommand実行前に起動するhookの責務を定める。
Git自身が起動するhook（`pre-commit`など）はcommitやpushのライフサイクルを検査するが、`reset`、`restore`、`clean`などの破壊的なsubcommandはGit hook eventを発生させないため、agent側のhookで拒否する。

## Git Guard

[executable_git-guard](../dot_local/bin/executable_git-guard)は`~/.local/bin/git-guard`へ配置する共有`PreToolUse` hookである。
Claude Codeは編集対象の`file_path`を渡し、Codexは`apply_patch`の見出しから変更pathを抽出する。
Bash commandでは両clientが`tool_input.command`を同じparserへ渡す。
Codexが渡すtop-level `cwd`はsession cwdであり、`exec_command`ごとの`workdir`はhook payloadに含まれない。
session cwdとは別のlinked worktreeを対象にするguarded Git verbは、`git -C <絶対worktree-path> <verb>`の形でcommand自体に対象を含める。

「Git guard」はdefault branchへの直接編集と、default branchのrefを進めるcommit、merge、pushを常時denyする。
chezmoi source treeと`hooks.gitguard.allow-default-branch-edit=true`を設定したrepositoryはdefault branchの制限から除外する。
この例外は破壊的なGit commandを許可しない。

default branch上でも、Gitがignoredと判定するpath（`git check-ignore -q`が0を返すpath）の編集は許可する。
ignoredのファイルは`git add -f`を使わない限りindexに入らず、default branch上のcommitも拒否されるため、default branchの履歴は変わらない。
`git check-ignore`はignore patternに一致する追跡済みのファイルを報告しないため、この許可は追跡済みのファイルに及ばない。
ignoredでないuntrackedのファイルの編集は引き続きdenyする。
許可すると、新しいファイルを作るだけの実装がfeature branchとworktreeを作らずに始まるからである。

除外対象のrepositoryはこのkeyだけを情報源とし、agent向けruleへ一覧を複製しない。
agentが除外可否を判定できるよう、agent向けruleが指定する2つの読み取り形式（`git config --get [--type=bool] <key>`と`git config get [--type=bool] <key>`）だけを許可する。
`hooks.gitguard.*`に触れるそれ以外の`git config`は、guardの自己無効化にあたりうるため常時denyする。
読み取りに見える書き込み（`git config --file get <key> true`など）もこの規則でdenyされる。

「Git guard」は次の破壊的な操作もrepositoryとbranchに関係なく常時denyする。

| Risk | Denied forms |
|---|---|
| Working-tree loss | `reset --hard/--merge`、worktreeを変更する`restore`、pathまたはforce指定の`checkout`、force指定の`switch`、dry-run以外の`clean` |
| Forced overwrite | worktreeを変更する`rm -f`、`mv -f`、force指定の`worktree add/remove`、`git wt -D/-M` |
| In-progress work loss | `merge/rebase/cherry-pick/revert/am`の`--abort`または`--skip` |
| Local recovery loss | `stash drop/clear`、force指定の`branch`、削除またはforce指定の`tag`、変更系`update-ref`、変更系`reflog`、`prune`、即時prune付き`gc` |
| History rewrite | `filter-branch`、`filter-repo` |
| Remote ref loss | leaseなしのforce push、force refspec、`push --mirror/--prune`、default branchに含まれていないremote branchの削除 |

`git wt`は`-D`、`-M`、`--allow-delete-default`をdenyし、`-d`と`-m`を許可する。

「Git guard」はindexだけを変更する`restore --staged`、安全確認付き`branch -d`と`git wt -d`、通常の`stash apply/pop`を許可する。
`push --force-with-lease`も許可するが、remote rewriteとして事前の明示確認は引き続き必要である。
dry-runを持つcommandはdry-run時だけ破壊的optionとの組み合わせを許可する。

`branch -d`と`branch --delete`は、`refs/heads/<branch>`のtipが`refs/heads/<default>`か、対象のworktreeでcheckout中のbranchに含まれる場合に限り許可する。
Gitの`-d`はupstreamにmerge済みのbranchも削除するため、そのcommitがremoteにしか残らない場合があるためである。
checkout中のbranchを基準に加えるのは、環境branchに向けたMRのmerge後に、そのbranchのworktreeから削除できるようにするためであり、どちらの基準でもcommitはローカルのbranchに残る。
detached HEADのworktreeでは、commitを保持するbranchがないため、checkout中のbranchを基準にしない。
checkout中のbranchを基準にするのは、Bash呼び出しが`git branch -d`の1つのcommandだけからなる場合に限る。
hookは実行前のHEADを読むため、先に実行されるcommandや、`&`や`|`で並行して実行されるcommandがHEADを動かすと、判定したbranchと`-d`の実行時のbranchが食い違うからである。
`cd`も数に含めるのは、`&`でbackgroundに回した`cd`はsubshellで実行され、hookが追跡した移動先と実際の作業directoryが食い違うからである。
名前は`refs/heads/`を付けて判定し、同名のtagが先に解決される誤判定を避ける。
branch名が静的に決まらない削除はdenyする。
remoteがあるのにdefault branchを解決できないrepositoryでの削除もdenyし、拒否理由で復旧の手順を示す。
存在しないbranch、remote-tracking ref（`-r`）、remoteのないrepositoryでの削除はGit自身の検査へ委ねる。
`git wt -d`はこの検査の対象外である。

default branch上の`merge --ff-only`は、merge先のcommitが`refs/remotes/origin/<default>`に含まれる場合に限り許可する。
local default branchをremoteへ追いつかせるだけで、新しい履歴を作らないためである。
それ以外のmergeの拒否理由は、`git pull`または`merge --ff-only`での同期と、feature branchからのMR/PRを示す。

remote MR/PR merge後のbranch cleanupでは、`refs/remotes/<remote>/<branch>`のtipが`refs/remotes/<remote>/<default>`に含まれる場合に限り、remote branchの削除を許可する。
削除の書き方は`push <remote> --delete <branch>`、`-d`、`:<branch>`のいずれでもよい。
判定にはremote-tracking refを使うため、実行前に`git fetch <remote>`で更新する。
fetchの後でremote側に追加されたcommitまでは検査できないので、それも保護したい場合は`--force-with-lease=refs/heads/<branch>:<expected-oid>`を併用する。
default branch自体の削除と、remote名やbranch名が静的に決まらない削除はdenyする。

denyは会話上の承認では解除できない。
操作が必要な場合はagentが対象状態と失われる内容を示し、operatorがcommandを対話的に実行する。
拒否が起きた時点で必要になる手順は、agent向けruleではなく拒否理由に置く。
破壊的操作の拒否理由は状態確認の3つのcommandと可逆な代替手段を示し、forced worktree removalの拒否理由はworktreeの変更を退避してから`--force`なしで再実行するよう示す。
default branchでの拒否理由はgit-worktree skillによるfeature branchとworktreeの作成を示し、除外keyへの書き込みの拒否理由は除外なしとして扱うよう示す。
default branch上のファイル編集の拒否理由は、commitしないclone localのファイルとしてoperatorが意図している場合に限り、そのpathを`info/exclude`へ追記して再実行するよう示す。
`info/exclude`は`.git`の下にあって作業ツリーに属さないため、その編集はdefault branchの判定対象にならない。

## Parsing And Limits

「Git guard」が防ぐのはagentの誤操作であり、意図的な回避は対象外とする。
回避への対処は、すべてのtool callを評価するclient自身のpermission review（Claude Codeのauto reviewerなど）が担う。
「Git guard」はstatic classifierであり、sandboxではない。

shell commandは`;`、`&&`、`||`、`|`、`&`、改行で区切り、各区切りのcommand位置にある`git`だけを検査する。
引数の中に現れる`git`という語は検査しない。
Gitのglobal optionはsubcommandの前で消費するため、`git -C <path> reset --hard`は直接呼び出した場合と同じ操作として扱う。
リダイレクトはshellが消費するので除去し、quoted literalとheredoc本文はcommandとして実行されないため検査しない。

literalな`cd`と`pushd`は、後続のcommandが解決する対象ディレクトリに反映する。
`-C`はgitと同じく、直前の位置からの相対で順に解決する。
移動先が変数を含むなど静的に決まらない場合は、refを進めるverbとpushをdenyする。
`--git-dir`、`--work-tree`、`GIT_DIR`、`GIT_WORK_TREE`による対象指定も解決しないため、同じくdenyする。
Codexの`exec_command.workdir`はhookから観測できないため、bare guarded verbをper-call workdirへ結び付けることもできない。

`sh -c`、`eval`、`xargs`、`source`、command substitution、process substitution、Git alias、動的なcommand名は解析しない。
これらの解析は2026-10の見直しで外した。
実際のsessionの記録では、この経路の検査が正しく拒否した例はなかった。
一方で、動的なcommand名の検査は、Gitと無関係なcommand（変数に入れたscriptの実行や算術展開）を20件誤って拒否していた。
回避を想定した検査を追加する前に、実際のsessionでその形が誤操作として起きているかを確かめる。

## Verification

候補実装の回帰確認には次を使用する。

```sh
python3 tests/git-guard/selftest.py dot_local/bin/executable_git-guard
python3 tests/git-guard/command-selftest.py dot_local/bin/executable_git-guard
python3 tests/git-guard/remote-delete-selftest.py dot_local/bin/executable_git-guard
python3 tests/git-guard/claim-check.py dot_local/bin/executable_git-guard
```

sourceをhomeへ反映した後はinstalled hookも同じfixtureで検査する。

```sh
python3 tests/git-guard/selftest.py ~/.local/bin/git-guard
python3 tests/git-guard/command-selftest.py ~/.local/bin/git-guard
python3 tests/git-guard/remote-delete-selftest.py ~/.local/bin/git-guard
python3 tests/git-guard/claim-check.py ~/.local/bin/git-guard
```

Claude CodeとCodexはhook設定を反映した後に再起動する。
Codexでは`/hooks`を開き、新しいhook hashをtrustする。
