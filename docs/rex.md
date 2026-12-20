<!-- Update when:
     - private_dot_config/rex/init.lua を変更したとき
     - dot_local/bin/fzf-widgets.sh の Rex 連携を変更したとき
     - Cloud Desktop の Rex server の導入方法を変えたとき -->

# Rex Config

`~/.config/rex/init.lua` (chezmoi-managed: `private_dot_config/rex/init.lua`) と、Rex に依存するシェル設定の人間向けリファレンス。

Rex の機能と設定項目は [Rex のドキュメント]( https://www.superlogical.com/rex/docs ) を参照のこと。

## init.lua

`init.lua` ではキーを割り当てていない。
herdr と Ghostty の設定には、Rex 側で対応させる項目がないためである。

## fzf の浮動パネル

`~/.local/bin/fzf-widgets.sh` (chezmoi-managed: `dot_local/bin/fzf-widgets.sh`) は、Rex の中 (`REX_BLOCK` がある場合) では呼び出し元ペインのウィンドウ中央に fzf を浮動レイヤーとして開く。
Rex の外では、プロンプトの下に fzf を表示する。

| キー | 動作 | パネルの幅 x 高さ |
|---|---|---|
| `ctrl+g` | ghq のリポジトリを選び、`cd` をコマンドラインに入れて実行する | 80% x 70% |
| `ctrl+w` | git worktree を選び、`cd` をコマンドラインに入れて実行する | 80% x 70% |
| `ctrl+t` | 選んだパスをコマンドラインに挿入する | 80% x 80% |
| `ctrl+r` | 選んだ履歴をコマンドラインに挿入する | 80% x 80% |
| `alt+c` | 選んだディレクトリへ `cd` する | 80% x 80% |

`ctrl+t`、`ctrl+r`、`alt+c` は fzf 標準のウィジェットであり、`fzf-widgets.sh` が fzf の `__fzfcmd` を差し替えて浮動レイヤーで開く。
どのキーも zsh のプロンプトでだけ動作する。

## Option キー

`alt+c` を使うには、Rex の Settings > Terminal > Keyboard > Option key を `left_sends_alt` にする。
この設定をしないと、Option+C で `ç` が入力される。
この設定は `init.lua` では指定できないため、chezmoi では管理しない。

## Cloud Desktop

Cloud Desktop (`devdsk`) には、次のコマンドで Rex server を導入する。

```
rex server install --label devdsk --yes ssh://devdsk
```

浮動パネルが開くのは、`rex -S devdsk` で開いたタブだけである。
`ssh devdsk` で接続したシェルには `REX_BLOCK` が渡らないため、プロンプトの下に fzf を表示する。
