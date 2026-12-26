# chezmoi source tree — Agent Contract

This repository is a chezmoi source tree for personal dotfiles.
On most machines it is the active chezmoi source, and its files are deployed to `~/` via `chezmoi apply`.
Some checkouts are plain git clones instead, so determine the checkout mode first.

## Checkout Mode

Before running any `chezmoi` command or editing a file, compare the active chezmoi source with this checkout's root.
Resolve both with `realpath`, because a symlinked home directory makes the raw paths differ:

```sh
[ "$(realpath "$(chezmoi source-path)")" = "$(realpath "$(git rev-parse --show-toplevel)")" ]
```

- Source mode: the paths match.
  Treat this checkout as the chezmoi source and follow the rest of this file as written.
- Plain mode: the paths differ, or `chezmoi` is not installed.
  This covers a clone under `ghq` on a machine whose chezmoi uses another source, and any linked worktree of the source tree.
  A `chezmoi` command without `--source` acts on the other source tree and the real home directory, so:
  - Do not run `chezmoi apply`, `diff`, `doctor`, `edit`, `add`, `re-add`, `init`, or `update`, and do not invoke the `managing-chezmoi-dotfiles` skill.
  - Edit files in this checkout directly and commit with plain `git`.
  - If `chezmoi` is not installed, skip the rendering check and report it as not run.
  - Otherwise check each changed template's rendering only with an isolated config, source, and destination, replacing `.zprofile` with its target:

    ```sh
    cfg="$(mktemp -d)/chezmoi.toml"; : > "$cfg"; dst=$(mktemp -d)
    root=$(git rev-parse --show-toplevel)
    chezmoi --config "$cfg" --source "$root" --destination "$dst" managed
    chezmoi --config "$cfg" --source "$root" --destination "$dst" cat "$dst/.zprofile"
    ```

## Purpose

Manage personal dotfiles: shell, terminal, editor, and CLI tool configurations, plus agent rules, hooks, and skills for Claude Code and Codex.

## Layout

- `dot_*` / `private_dot_*` — deployed as `~/.<name>` (e.g. `dot_zshrc.tmpl` → `~/.zshrc`); a `.tmpl` suffix marks a chezmoi template
- `private_dot_config/mise/config.toml` — CLI tool definitions installed by `mise install`
- `dot_claude/` — Claude Code settings, `CLAUDE.md`, statusline, and hooks (`docs/claude.md`)
- `dot_codex/` — Codex `hooks.json` and the auto-fmt hook (`docs/agent-hooks.md`)
- `dot_local/bin/executable_*-guard` — Claude Code and Codex `PreToolUse` guard hooks (`docs/agent-hooks.md`, fixtures in `tests/`)
- `private_dot_apm/` — apm manifest and lockfile for agent skills and the shared agent rules, deployed as `~/.apm/` (`docs/external-skills.md`); the rules' source of truth is `rules/` in mskt4440/agent-skills, so edit them there
- `run_onchange_after_install-apm-skills.sh.tmpl` — runs `apm install -g --frozen` (retrying once without `--frozen` if it fails) and then `apm compile -g` on apply when the manifest or lockfile changes (not deployed)
- `.chezmoi.toml.tmpl` — chezmoi's own config (autoCommit / autoPush)
- `.chezmoiexternal.toml.tmpl` — externally-fetched files
- `.chezmoiignore` — source-only files excluded from deployment
- `install.sh` — bootstrap script for a new macOS or Linux machine (source-only, not deployed)
- `docs/` — internal documentation (source-only, not deployed)
- `tests/` — hook fixtures (source-only, not deployed); run them with the commands in `docs/agent-hooks.md` § 契約と実装を照合する
- `AGENTS.md` / `CLAUDE.md` — agent instructions (source-only, not deployed)

## Editing Guidance

- Source mode, chezmoi-managed dotfiles: invoke the `managing-chezmoi-dotfiles` skill when it is available — it is the authoritative source.
- Source-only files with no home target (`AGENTS.md`, `CLAUDE.md`, `docs/`, `README.md`, `install.sh`, `.chezmoiignore`, `.chezmoiexternal.toml*`, etc.): edit in the source tree directly, then manual `git add / commit / push`.
  autoCommit does NOT fire for source-only edits.
- When adding a source-only file, list it in `.chezmoiignore`; otherwise chezmoi deploys it to `~/`.

## Safety Boundaries

- Do not write credential store paths, entry names, or retrieval chain details into any committed file.
- Do not break existing `.tmpl` template logic.
  In source mode, verify with `chezmoi diff` before applying; in plain mode, verify with the isolated rendering above.
- In source mode, run `chezmoi doctor` after structural changes to confirm no regressions.
- Source-only files listed in `.chezmoiignore` must never acquire a `dot_` prefix or otherwise become deploy targets.
