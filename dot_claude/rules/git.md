# Git

## Development Workflow

- Create the branch and its worktree before the task's first Edit or Write, not once implementation is already underway.
  This holds even when the change being made is an edit to the branching rules or the branching skill itself.
  **Why:** starting file edits straight after plan approval is how commits land on the default branch; a mid-task detour such as an AskUserQuestion is enough to lose the not-yet-done branch step, and the skill appearing in the available list does not make it fire.
- Use conventional commits for commit messages
- Direct-to-main permission is NOT enumerated in this file.
  The `git-guard` per-repo exemption is the single source of truth.
  Read it before the task's first Edit or Write with `git -C <repo> config --get --type=bool hooks.gitguard.allow-default-branch-edit`.
  `true` permits direct-to-main work in that repo; any other result requires the standard merge-with-review flow, including personal single-author repos.
  The chezmoi source tree (`~/.local/share/chezmoi`) is exempt by path rather than by this key, and the `managing-chezmoi-dotfiles` skill owns its review and delivery flow.
  **Why:** copying the exempt-repo list into this file created two places to maintain, and the copy silently went stale when the guard renamed its key.
- Delete a merged remote feature branch only after explicit authorization for that exact branch.
  Run `git -C <default-checkout> fetch origin`, then `git -C <default-checkout> push origin --delete <branch>`.
  `git-guard` allows the delete only when `origin/<default-branch>` already contains `origin/<branch>`.

## Commands

- Prefer modern subcommands over deprecated aliases (e.g., git switch/restore over git checkout)
- Use `git push` plus the managing-git-delivery skill for PR and issue operations

## Destructive Operations

The shared `git-guard` denies Git operations that can discard working-tree content, refs, stashes, reflogs, or remote refs.
The denial is final even after conversational approval because `PreToolUse` hooks cannot verify that approval.
When one of these operations is necessary, do not retry or bypass the hook; follow the inspection steps and reversible routes its denial lists, then show the operator what will be lost and provide the exact command for manual execution.
**Why:** a `git restore` on a slide JSON discarded a session's worth of hand edits that were never committed, and the discarded diff existed nowhere else.

That paragraph names a category, not a decision procedure, and the category has permitted members — the merged remote-branch cleanup above, and the local `git branch -d` in the `managing-git-worktrees` skill's After merge section.
Never tell the operator that `git-guard` denies a specific command on the strength of the category alone.
Read the guard's own classification for that verb first; run the command and report the denial it actually emitted only when that command is one you are already authorized to run.
The per-verb treatment is not derivable from the wording: `git branch -d` of a merged branch is not denied while `git tag -d` always is, so no "the safe form is allowed" generalization holds.
Predicting a denial hands back work the agent was able to do, and the prediction arrives dressed as a constraint the operator cannot easily challenge.

## Working Directory

- Read-only inspection in a working tree outside CWD MUST use `git -C <path> ...` — never `cd <path> && git ...`.
  **Why:** the `cd + git` compound triggers a permission prompt every call (Claude Code guards against untrusted hooks in the target directory).
- Classify the target worktree by resolving its actual path via `git worktree list` and comparing against `$CLAUDE_PROJECT_DIR`.
  Do NOT infer the path from `wt.basedir` — that config only affects new-worktree placement and does NOT describe where existing worktrees live.
- For worktrees whose resolved path is INSIDE `$CLAUDE_PROJECT_DIR`, `cd <path>` in its own Bash call is the primary route: the CWD persists, and a plain `git commit` / `git push` from there is judged against the worktree's own branch, so no `-C` is needed.
  Do NOT `-C`-chain sustained mutations from the current CWD instead of moving there — the prompt keeps showing the source branch and obscures which worktree the mutation landed in.
- To aim a git command at a working tree other than the current CWD, name it with `git -C <path> <verb> ...`.
  `git-guard` resolves `-C` and a literal `cd` as the shell does, but denies a ref-advancing verb or push whose target sits behind a shell variable or `--git-dir` / `GIT_DIR`.
  Naming the target this way is the route the guard's own denial message prescribes, so it is not a governance bypass.
- For working trees OUTSIDE `$CLAUDE_PROJECT_DIR` (a separate repo checkout, or a worktree whose resolved path escapes the repo root), open a new Claude Code session with CWD = target working tree, or spawn a subagent with CWD = target.
  `cd` in-session does not move `$CLAUDE_PROJECT_DIR`, and the harness resets CWD after a call whose target is outside it, so continued work from the original session uses the wrong project context.
  When the session runs inside Rex, open that Claude Code session as a new tab in the current Rex session (`rex window new <name> -c <path>`), not as a new Rex session (`rex new`).
- Read the target working tree's CLAUDE.md and show the user its branch state before the first mutation regardless of route.

## Repository

- Clone with `ghq get`, not `git clone`
- Repository root: determined by `ghq root` output
- Creating or switching worktrees goes through the `managing-git-worktrees` skill — invoke it instead of improvising the commands, and let it resolve paths.

## Cherry-pick

- Do not use cherry-pick to move changes between branches
- Instead, create a new branch from the target base (e.g., main) and redo the changes
- Cherry-pick is only acceptable for hotfix backports where the original commit is well-isolated: `git cherry-pick --no-commit <sha>` applies without conflicts AND touches no file modified by intervening commits
- "Redo the changes" implementation: `git restore --source=<commit-or-ref> -- <paths>` copies the WHOLE file state at that commit, not the commit's diff — it silently imports any unrelated earlier changes to those files.
  Use it only when the files' full state at the source commit equals target base + the intended change; verify with `git diff <target-base> <commit> -- <paths>` before restoring.
  Otherwise redo the edit by hand.
