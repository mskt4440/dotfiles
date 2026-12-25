<!-- Update when:
     - Claude CodeまたはCodexのhook登録を追加、削除、変更したとき
     - 共有guardの拒否、許可、対象外、失敗時挙動を変更したとき
     - hookのfixtureを変更したとき
     - 外部ツールがsettings.jsonへ登録するhookが変わったとき -->

# Agent Hook Contracts

この文書は、このrepositoryが実装を管理するagent client（Claude Code、Codex）向けhookの期待挙動を定義する。
設定ファイルはhookを起動するeventとmatcherを定義し、この文書は起動後の判定と副作用を定義する。
Claude CodeとCodexの両方にhookを登録している。

## 登録と実装の対応

| hook | client | event | 主な作用 | fixture |
|---|---|---|---|---|
| `git-guard` | Claude Code、Codex | `PreToolUse` | default branchへの直接変更とGit状態を失う操作を拒否 | `tests/git-guard/` |
| `package-management-guard` | Claude Code、Codex | `PreToolUse` | system runtime、global CLI、host toolの禁止された導入と削除を拒否 | `tests/package-management-guard/selftest.py` |
| `terraform-guard` | Claude Code、Codex | `PreToolUse` | AWS Emulator向けの呼び出しを除き、`terraform apply`と`terraform destroy`を拒否 | `tests/terraform-guard/selftest.py` |
| `auto-fmt.sh` / `auto-fmt.mjs` | Claude Code / Codex | `PostToolUse` | 編集後の対応ファイルを整形 | `tests/auto-fmt/selftest.sh` |

Claude Codeの登録元は`dot_claude/settings.json`、Codexの登録元は`dot_codex/hooks.json`である。
Codexではshell commandが`Bash`、`apply_patch`が`Edit`と`Write`のmatcherに一致する。
Codexはtrustしていないnon-managed hookを実行しないため、hook定義を変更した後は`/hooks`から新しいhashをtrustする。

## 外部ツールが登録するhook

`SessionStart`のRexのhook（`rex __internal session-start --agent claude`と`--agent codex`）は、`rex skill setup`が`~/.claude/settings.json`と`~/.codex/hooks.json`へ書き込んだものである。
処理はrex CLIが行うため、このrepositoryは実装とfixtureを持たず、登録だけを`dot_claude/settings.json`と`dot_codex/hooks.json`に保持する。
`rex skill setup`の再実行で登録が変わったときは、`chezmoi re-add ~/.claude/settings.json ~/.codex/hooks.json`でsourceへ取り込む。
取り込む前に`chezmoi apply`を実行すると、ホーム側の登録がsourceの内容で上書きされる。

## 判定結果の読み方

安全境界を担う`PreToolUse` hookは、拒否対象にだけ`permissionDecision: "deny"`を返す。
この文書で「許可」と記載する操作はhookが拒否しないことを意味し、clientの通常のpermission flowによる拒否や確認を免除しない。

`git-guard`、`package-management-guard`、`terraform-guard`はcommand lineを静的に解析するguardrailであり、sandboxではない。
外部scriptや環境変数に隠されたcommand、実行時に生成されるcommand、難読化された入力を網羅しない。

`git-guard`は保護対象commandのrepositoryやbranchを解決できない場合にfail-closedとし、予期しない内部例外ではfail-openとする。
ほかの共有guardは不正なpayload、対象値の欠落、内部例外でfail-openとし、JSONを返さない。
この失敗時挙動は安全性だけでなく可用性との境界であるため、実装変更時にfixtureで固定する。

## Git操作の保護

`git-guard`の拒否範囲、許可範囲、shell parserの範囲は[git-hooks.md](git-hooks.md)を契約とする。

## Package導入経路の保護

`package-management-guard`は、project環境とsystem runtimeの境界をcommandの形から判定する。
拒否する導入経路は次の通りである。

| 分類 | 拒否する形 |
|---|---|
| Python package | `pip install`、version付き`pip`、`python -m pip install`、`--break-system-packages` |
| Python standalone CLI | `pipx install`、`uv tool install` |
| Python system runtime | `uv pip install/sync --system`、有効値の`UV_SYSTEM_PYTHON`を伴う`uv pip install/sync` |
| Ruby package | `gem install` |
| Node.js global package | `npm`、`pnpm`、`bun`の`-g`、`--global`、`--location=global`付き`add/i/install` |
| Yarn global package | `yarn global add`、global指定付き`yarn add` |
| Host tool | `brew`の`install`、`uninstall`と、`mise`の`install`、`uninstall`、`use`、`u` |

`UV_SYSTEM_PYTHON`は大文字と小文字を区別せず、空文字、`0`、`false`、`no`、`off`以外の値をsystem指定として扱う。
`pip install`はactiveなvirtual environment内でも拒否し、Python projectの導入には`uv pip install`または`uv add`を使用する。
project-localな`npm install`と`npm ci`、virtual environmentを対象とする`uv pip install`、`uv add`、`uv tool run`、`pipx run`は許可する。
host toolの導入と削除はagentから実行せず、operatorへ委ねる。

parserはcommand chain、`mise exec --`、shell runner、`xargs`、command substitution、process substitution、group、function bodyを再帰的に検査する。
shell runnerの`-c`引数は引用されていても検査し、`printf`や`rg`の文字列引数とheredoc本文はcommandとして扱わない。
function bodyは定義だけで実行しない場合も検査する。
外部scriptの本文と再帰深度3を超える間接実行は検査対象外である。

## Terraform変更操作の保護

`terraform-guard`は`terraform apply`と`terraform destroy`を拒否する。
`terraform apply -destroy`、`-chdir`などのglobal option、絶対pathの実行ファイル、wrapperやshell runnerの内側にある同じsubcommandも拒否対象である。

`terraform plan`、`terraform plan -destroy`、`terraform fmt`、`terraform validate`は許可する。
したがって、後述するAWS Emulator向けの例外を除き、agentはplanまで実行できるが、plan fileを使うapplyも実行できない。
`terraform import`、`terraform state`、`terraform taint`、`terraform untaint`、workspace操作はこのhookの判定対象外であり、通常のpermission flowへ戻す。

AWS Emulatorへ向けた`terraform apply`と`terraform destroy`は許可する。
許可するのは、同じsegmentの前置き代入（`env` wrapperの後ろを含む）が次の条件をすべて満たす呼び出しである。

- `AWS_ENDPOINT_URL`が`https://127.0.0.1:<port>`である。
- `AWS_SHARED_CREDENTIALS_FILE`が`~/.aws/emulator/<port>/emulator_credentials`、`AWS_CONFIG_FILE`が`~/.aws/emulator/<port>/config`であり、どちらの`<port>`も`AWS_ENDPOINT_URL`と一致する。
- `AWS_PROFILE`、`AWS_DEFAULT_PROFILE`、`AWS_ACCESS_KEY_ID`、`AWS_SECRET_ACCESS_KEY`、`AWS_SESSION_TOKEN`を代入していない。
- hookのprocess環境に前項の変数がある場合は、`env -u <変数名>`または`env -i`で外している。

pathの先頭にある`~/`、`$HOME/`、`${HOME}/`は、展開済みのhome pathと同じものとして扱う。
許可される呼び出しの例を次に示す。

```sh
env -u AWS_PROFILE \
  AWS_ENDPOINT_URL=https://127.0.0.1:9297 \
  AWS_SHARED_CREDENTIALS_FILE="$HOME/.aws/emulator/9297/emulator_credentials" \
  AWS_CONFIG_FILE="$HOME/.aws/emulator/9297/config" \
  AWS_CA_BUNDLE="$HOME/.aws/emulator/9297/ca.pem" \
  terraform apply -auto-approve
```

endpointに加えて資格情報のpathも条件にするのは、endpointの指定だけでは接続先を確定できないためである。
Terraform AWS providerでは、provider blockの`endpoints`が`AWS_ENDPOINT_URL`より優先される。
一方、Emulatorの資格情報はEmulatorが起動ごとに生成し、その起動中のEmulatorだけが受け付ける。
そのため、endpointの判定が外れて実際のAWSへ要求が送られても、認証で失敗する。
資格情報の性質は[Pointing your AWS SDK at AWS Emulator]( https://docs.aws.amazon.com/emulator/latest/userguide/point-sdk-to-emulator.html )に基づく。

`export`で先に設定した変数、`sudo`より前の代入、shell runnerの外側の代入は条件として扱わず、拒否する。
provider blockが`profile`、`access_key`、`shared_credentials_files`などで資格情報を明示する構成では、前置き代入の資格情報が使われないため、このhookは実際のAWSへのapplyを防げない。
hookは`.tf`を読まないので、この構成でないことはEmulatorへapplyする前に利用者が確認する。
Claude Codeでは、hookはClaude Code本体のprocess環境（`settings.json`の`env`を含む）を引き継ぎ、Bash toolのshellはその環境の上でshell profileを読み込む。
`settings.json`の`env`は`AWS_PROFILE`を設定するため、Emulatorへのapplyとdestroyは`env -u AWS_PROFILE`を付けた形でだけ許可される。
Codexでhookのprocess環境と`exec_command`のshell環境が一致するかは未確認である。
`CLAUDE_ENV_FILE`経由でBash commandだけに渡る変数はhookから検出できない。

parserはcommand chain、`mise exec --`、shell runner、`xargs`、command substitution、process substitution、group、function bodyを再帰的に検査する。
shell runnerの`-c`引数は引用されていても検査し、`printf`や`rg`の文字列引数とheredoc本文はcommandとして扱わない。
function bodyは定義だけで実行しない場合も検査する。
外部scriptの本文、alias、変数に格納した実行ファイル名、`tofu`など`terraform`以外の実行ファイル、再帰深度3を超える間接実行は検査対象外である。

## 自動整形

`auto-fmt.sh`はClaude Codeの`Edit`または`Write`が完了した後に、存在する対象ファイルを拡張子で分類する。
`auto-fmt.mjs`はCodexの`apply_patch`から`Add File`と`Update File`のpathを抽出し、moveでは移動先を対象とする。
削除されたファイル、存在しないファイル、同じpatch内で重複するpathは整形対象に含めない。

| 拡張子 | command |
|---|---|
| `.tf` | `terraform fmt <file>` |
| `.py` | `uvx ruff format <file>` |
| `.ts`、`.tsx`、`.js`、`.jsx`、`.json` | `biome format --write <file>` |

対象外の拡張子、存在しないファイル、formatterが`PATH`にない場合は何もしない。
`uvx`は環境にruffがなければ取得処理を行う可能性がある。
formatterのstderrと非zero終了は無視するため、整形失敗はtool callを失敗させない。
不正なpayload、Claude Code側の`jq`解析失敗、Codex側のpatch解析失敗もfail-openとする。

このhookは編集済みファイルへ追加のwriteを行う。
formatterの設定とversionによって出力が変わるため、formatter自体の再現性は各projectまたは導入方法で管理する。

## 契約と実装を照合する

共有guardを変更するときは、該当する拒否例と許可例をfixtureへ追加してから実装を変更する。
登録、実装、fixture、本文の4点が同じhook名と挙動を示すことを差分レビューで確認する。

```sh
jq -e . dot_claude/settings.json >/dev/null
jq -e . dot_codex/hooks.json >/dev/null
python3 tests/package-management-guard/selftest.py dot_local/bin/executable_package-management-guard
python3 tests/terraform-guard/selftest.py dot_local/bin/executable_terraform-guard
bash tests/auto-fmt/selftest.sh dot_claude/hooks/executable_auto-fmt.sh dot_codex/hooks/executable_auto-fmt.mjs
```

`git-guard`の検証は[git-hooks.md](git-hooks.md)のVerificationを使う。
