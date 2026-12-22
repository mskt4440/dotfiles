# Shell

## File Content Search

- Prefer `rg` (ripgrep) over `grep` — faster, respects .gitignore by default

## Filesystem Search

- Prefer `fd` over `find` — faster, simpler syntax, respects .gitignore
- Fall back to `find` only for features `fd` doesn't cover (e.g., complex `-exec` chains)

## File Diff

- When the **agent** needs to parse diff output itself (e.g. decide what changed to decide the next action), use plain `diff -u <file-a> <file-b>` — a pager's TUI is for the user, not for machine consumption
- For git-tracked changes, prefer `git diff` / `git diff --cached`

## JSON Processing

- Prefer `jq` over manual parsing with `grep`/`awk` for JSON data

## Working Directory

- Prefer path-argument forms (`fd <pat> <path>`, `rg <pat> <path>`, `ls <path>`) over `cd <path> && ...` for read-only inspection.
  **Why:** `cd <other-path> && ...` compounds are what trigger permission prompts (target-dir hook execution risk); path-argument forms bypass this without weakening the guard.
- `cd` is only appropriate when the operation itself genuinely needs the target as CWD (build scripts resolving relative paths, tools without a `-C` / path-arg equivalent).
  It is not a substitute for the path-arg form.

## Aliases in the agent's shell

The Bash tool's shell is initialized from the user's profile, so `~/.zshrc` aliases are in effect.

- `rm`, `mv`, `cp` carry `-i`.
  A confirmation prompt in a non-interactive shell receives EOF, the operation is skipped, and the exit status can still be 0 — so `rm <path> && echo done` prints `done` while the file survives.
  Invoke these through `command` (`command rm <path>`), and confirm the outcome by inspecting the target afterwards rather than trusting `&&`.
- Output-shape aliases change what a command prints: `ls` is `eza`, `tree` is `eza -T`, `df` and `du` carry `-h`, `mkdir` carries `-p`.
  Do not parse their output against the BSD/GNU format, and do not read `-h` sizes as byte counts.
- `ls` runs eza, so its flags and output follow eza rather than BSD/GNU `ls`.
  Use eza's own forms — `ls -1 <path>` for one name per line, `ls -la <path>` for details — and prefer `fd` when the names feed another command.
  When `ls` fails or prints something unexpected, run `type ls eza` and fix the invocation within eza instead of switching to `command ls`.
  **Why:** falling back to `command ls` made an alias bug disappear from view — `--icons` consumed the path argument — instead of surfacing it.

When a command's behaviour does not match its documentation, run `type <cmd>` before looking for a deeper cause.

**Why:** a delete reported as successful left both target files in place, and the alias was found only after the operator pointed at the surviving files.

## Non-Interactive Execution

- Use non-interactive flags (`--force`, `--yes`, `-y`, etc.) to avoid hanging on confirmation prompts
- Pipe `yes` or use `echo y |` as a last resort if no flag is available
- These flags are only for suppressing confirmation prompts of an already-approved operation.
  NEVER add a flag that changes the operation's semantics (e.g. `git push --force`, overwrite behavior of `cp -f` onto existing files) to satisfy this rule.
