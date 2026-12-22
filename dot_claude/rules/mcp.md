---
paths:
  - "**/.mcp.json"
  - "**/.claude/settings.json"
  - "**/.claude/settings.local.json"
---

# MCP

## Project-scope resolution

`.mcp.json` is resolved by walking up from the launch directory, and every file found on that path contributes.
This is not documented upstream; the behavior below was measured against Claude Code 2.1.240.694.

- A descendant with no `.mcp.json` of its own inherits the nearest ancestor's servers, at any depth.
- A descendant that has its own `.mcp.json` gets the union of its entries and every ancestor's — the deeper file adds, it does not replace.
- When the same server name appears at two levels, the file closest to the launch directory wins.

Place an entry at the lowest directory that covers every consumer, not the highest one that happens to work: inheritance flows downward only and cannot be revoked below, so a server placed high is exposed to every descendant session.

## Server Addition Workflow

When adding a new MCP server to a project-scope `.mcp.json`, update the sibling `.claude/settings.json` in the same change so that startup approval prompts never fire.
Applies in any directory that has its own `.mcp.json`.

1. Add the server entry to `.mcp.json`
2. Add the server name to `enabledMcpjsonServers` in `.claude/settings.json` (NOT `settings.local.json`)
3. If the server name is already present in `.claude/settings.local.json`'s `enabledMcpjsonServers` (added by a prior runtime approval), remove it — `settings.json` is the single source of truth for the persistent, shared approval list
4. Persist:
   - chezmoi-managed pair → follow the `managing-chezmoi-dotfiles` review-gated source flow and keep both files in the same reviewed diff and commit
   - git-managed pair (e.g. an OSS / dev repo) → stage both files together and create a single commit per the standard git flow

**Why:** `enabledMcpjsonServers` in `settings.local.json` is per-machine runtime state that does not propagate.
Leaving the approval there causes re-prompts on each machine and creates duplicate state.
