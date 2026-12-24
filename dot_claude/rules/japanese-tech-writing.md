# Japanese Tech Writing Auto-trigger

When generating or editing Japanese technical prose, invoke `/writing-japanese-tech-docs` to load the style constraints before writing.

## In-scope

- `docs/` 配下の技術文書
- README.md（日本語で書く場合）
- Proposal, ADR, requirements
- ブログ記事下書き
- Obsidian ドラフト系ノート（他者に渡す文書の下書き）

## Out-of-scope

- 要約（MTG サマリ）
- MTG メモ、TODO、速記ノート
- 会話応答（persona が制御）
- スライド本文
- コードコメント（英語で書く）
- PR/MR descriptions and issue bodies

## Default for unlisted classes

Anything not listed above is in-scope only if the text will be delivered verbatim to another human reader as a document; otherwise out-of-scope.
