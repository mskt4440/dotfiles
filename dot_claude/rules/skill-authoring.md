---
paths:
  - "**/SKILL.md"
  - "**/skills/**"
---

# Skill Authoring

## Workflow ownership

The `skill-creator` skill owns general authoring, evaluation, description optimization, and validation guidance.

Invoke the `managing-chezmoi-dotfiles` skill before changing a locally published skill.
It owns source classification, persistence, and publication targets for this repository.

## Local overlays

- Preserve an existing skill's name.
  For a new skill, follow the gerund-prefix naming convention in the agent-skills repository's `AGENTS.md`.
- Write `description` in third person and include both what the skill does and when it triggers.
- Keep direct references one level from `SKILL.md`.
  Add a contents list to a reference file over 100 lines.
- Run `uv run --with pyyaml python ~/.claude/skills/skill-creator/scripts/quick_validate.py <skill-dir>` before declaring a Claude-published skill ready.
- Name MCP tools by the exact identifier exposed by the active harness, copied from its tool list rather than reconstructed.
- Claude substitutes `$ARGUMENTS`, `$ARGUMENTS[N]`, `$N`, and declared argument names in skill bodies.
  Escape a literal `$` before those forms with one backslash.
- Inside `$( )`, write shell `case` patterns in parenthesized form, such as `(x)`, for compatibility with the shells shipped by macOS.
- Test each Claude model that the skill is intended to support; tuning against one model does not establish behavior for another.

## Rules and skills

Rules point to skills for procedures; skills state their own constraints without pointing back to rules.
A mandatory trigger may appear in both an always-loaded rule and the skill description, but operational steps live in the skill except as allowed below.

When the description alone does not load the skill reliably, add a deterministic trigger before moving steps into a rule:

- A procedure that must run before a command gets a `PreToolUse` hook that denies the call while the procedure's result is missing from it, and names the skill in `permissionDecisionReason`.
  `additionalContext` arrives alongside the tool result, after the command has run, so use it only for guidance that is still useful afterwards.
- A procedure that starts from editing a file may keep its steps in a rule scoped with `paths:` to those files.

Put operational steps in an always-loaded rule only when neither trigger fits.
**Why:** a path-scoped rule loads only when a matching file is read or written, so a command-started procedure scoped that way is missed whenever the command runs before any matching file is touched; an always-loaded rule spends context in every session.

Claude skill behavior is documented at https://code.claude.com/docs/en/skills.
General authoring guidance is documented at https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices.
