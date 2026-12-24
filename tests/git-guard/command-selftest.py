#!/usr/bin/env python3
"""Regression tests for the shared Git PreToolUse guard."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
HOOK = (
    Path(sys.argv[1]).expanduser().resolve()
    if len(sys.argv) > 1
    else REPO_ROOT / "dot_local/bin/executable_git-guard"
)

CASES = [
    ("reset hard", "git reset --hard HEAD", "DENY"),
    ("reset merge with selector", "git -C /tmp reset --merge ORIG_HEAD", "DENY"),
    ("absolute git", "/opt/homebrew/bin/git reset --hard", "DENY"),
    ("restore worktree default", "git restore file.txt", "DENY"),
    ("restore explicit worktree", "git restore --worktree file.txt", "DENY"),
    ("restore staged and worktree", "git restore -SW file.txt", "DENY"),
    ("restore staged negated", "git restore --staged --no-staged file.txt", "DENY"),
    ("checkout path", "git checkout -- file.txt", "DENY"),
    ("checkout tree path", "git checkout HEAD -- file.txt", "DENY"),
    ("checkout force", "git checkout -f main", "DENY"),
    ("checkout force branch reset", "git checkout -B feat/x HEAD", "DENY"),
    ("checkout conflict side", "git checkout --ours file.txt", "DENY"),
    ("switch force", "git switch -f feat/x", "DENY"),
    ("switch discard", "git switch --discard-changes feat/x", "DENY"),
    ("switch force create", "git switch -C feat/x HEAD", "DENY"),
    ("clean force", "git clean -fd", "DENY"),
    ("clean ignored", "git clean -fdx", "DENY"),
    ("clean interactive", "git clean -i", "DENY"),
    ("clean config-dependent", "git clean", "DENY"),
    ("clean dry run negated", "git clean --dry-run --no-dry-run -f", "DENY"),
    ("clean exclude resembles dry run", "git clean -e -n -f", "DENY"),
    ("rm force", "git rm -f file.txt", "DENY"),
    ("rm recursive force", "git rm -rf dir", "DENY"),
    ("mv force", "git mv -f old new", "DENY"),
    ("worktree remove force", "git worktree remove -f ../wt", "DENY"),
    ("worktree add force", "git worktree add -f ../wt feat/x", "DENY"),
    ("worktree add reset branch", "git worktree add -B feat/x ../wt HEAD", "DENY"),
    ("git-wt force delete", "git wt -D feat/x", "DENY"),
    ("git-wt force move", "git wt -M feat/x feat/y", "DENY"),
    ("git-wt default override", "git wt -d main --allow-delete-default", "DENY"),
    ("merge abort", "git merge --abort", "DENY"),
    ("rebase abort", "git rebase --abort", "DENY"),
    ("rebase skip", "git rebase --skip", "DENY"),
    ("cherry-pick abort", "git cherry-pick --abort", "DENY"),
    ("cherry-pick skip", "git cherry-pick --skip", "DENY"),
    ("revert abort", "git revert --abort", "DENY"),
    ("am skip", "git am --skip", "DENY"),
    ("stash drop", "git stash drop stash@{0}", "DENY"),
    ("stash clear", "git stash clear", "DENY"),
    ("branch force delete", "git branch -D feat/x", "DENY"),
    ("branch force reset", "git branch -f feat/x HEAD", "DENY"),
    ("branch force move", "git branch -M old new", "DENY"),
    ("branch force copy", "git branch -C old new", "DENY"),
    ("tag delete", "git tag -d v1", "DENY"),
    ("tag force", "git tag -f v1 HEAD", "DENY"),
    ("update ref", "git update-ref refs/heads/main HEAD~1", "DENY"),
    ("update ref delete", "git update-ref -d refs/heads/feat/x", "DENY"),
    ("reflog delete", "git reflog delete HEAD@{1}", "DENY"),
    ("reflog drop", "git reflog drop --all", "DENY"),
    ("reflog expire", "git reflog expire --expire=now --all", "DENY"),
    ("prune", "git prune", "DENY"),
    ("prune now", "git prune --expire now", "DENY"),
    ("gc immediate prune", "git gc --prune=now", "DENY"),
    ("gc all prune", "git gc --prune=all", "DENY"),
    ("filter branch", "git filter-branch -f -- --all", "DENY"),
    ("filter repo", "git filter-repo --force", "DENY"),
    ("push force", "git push --force origin feat/x", "DENY"),
    ("push short force", "git push -f origin feat/x", "DENY"),
    ("push clustered force", "git push -uf origin feat/x", "DENY"),
    ("push force refspec", "git push origin +feat/x:feat/x", "DENY"),
    ("push unfetched delete refspec", "git push origin :feat/x", "DENY"),
    ("push unfetched delete", "git push --delete origin feat/x", "DENY"),
    ("push unfetched short delete", "git push -d origin feat/x", "DENY"),
    ("push mirror", "git push --mirror origin", "DENY"),
    ("push prune", "git push --prune origin", "DENY"),
    (
        "push dry run negated",
        "git push --dry-run --no-dry-run --force origin feat/x",
        "DENY",
    ),
    ("wrapped git", "sudo -u root git reset --hard", "DENY"),
    ("chained command", "printf ok && git clean -fd", "DENY"),
    ("piped command", "printf ok | git stash drop", "DENY"),
    ("line continuation", "git push \\\n  --force origin feat/x", "DENY"),
    ("brace group", "{ printf ok; git reset --hard; }", "DENY"),
    ("subshell group", "(git reset --hard)", "DENY"),
    ("loop body", "for f in a b; do git clean -fd; done", "DENY"),
    ("status", "git status --short", "ALLOW"),
    ("reset soft", "git reset --soft HEAD~1", "ALLOW"),
    ("reset mixed", "git reset --mixed HEAD", "ALLOW"),
    ("reset path", "git reset HEAD -- file.txt", "ALLOW"),
    ("reset patch", "git reset -p HEAD -- file.txt", "ALLOW"),
    ("restore staged", "git restore --staged file.txt", "ALLOW"),
    ("restore staged source", "git restore -S --source=HEAD file.txt", "ALLOW"),
    ("restore staged patch", "git restore -Sp file.txt", "ALLOW"),
    ("checkout branch", "git checkout feat/x", "ALLOW"),
    ("checkout create branch", "git checkout -b feat/x", "ALLOW"),
    ("switch branch", "git switch feat/x", "ALLOW"),
    ("switch create branch", "git switch -c feat/x", "ALLOW"),
    ("clean dry run", "git clean -nfdx", "ALLOW"),
    ("clean long dry run", "git clean --dry-run -fd", "ALLOW"),
    ("rm tracked file", "git rm file.txt", "ALLOW"),
    ("rm cached force", "git rm --cached -f file.txt", "ALLOW"),
    ("rm dry run force", "git rm -nf file.txt", "ALLOW"),
    ("mv", "git mv old new", "ALLOW"),
    ("mv dry run force", "git mv -nf old new", "ALLOW"),
    ("worktree safe remove", "git worktree remove ../wt", "ALLOW"),
    ("worktree normal add", "git worktree add -b feat/x ../wt HEAD", "ALLOW"),
    ("git-wt safe delete", "git wt -d feat/x", "ALLOW"),
    ("git-wt safe move", "git wt -m feat/x feat/y", "ALLOW"),
    ("merge continue", "git merge --continue", "ALLOW"),
    ("rebase continue", "git rebase --continue", "ALLOW"),
    ("rebase quit", "git rebase --quit", "ALLOW"),
    ("stash apply", "git stash apply stash@{0}", "ALLOW"),
    ("stash pop", "git stash pop", "ALLOW"),
    ("stash push", "git stash push -u", "ALLOW"),
    ("stash implicit push message", "git stash -m clear", "ALLOW"),
    ("branch safe delete", "git branch -d feat/x", "ALLOW"),
    ("branch move", "git branch -m old new", "ALLOW"),
    ("tag create", "git tag v1 HEAD", "ALLOW"),
    ("update ref help", "git update-ref --help", "ALLOW"),
    ("update ref short help", "git update-ref -h", "ALLOW"),
    ("reflog show", "git reflog show HEAD", "ALLOW"),
    ("reflog format resembles command", "git reflog --format drop", "ALLOW"),
    ("reflog delete dry run", "git reflog delete -n HEAD@{1}", "ALLOW"),
    ("reflog expire dry run", "git reflog expire --dry-run --all", "ALLOW"),
    ("prune dry run", "git prune -n", "ALLOW"),
    ("gc default", "git gc", "ALLOW"),
    ("gc normal expiry", "git gc --prune=2.weeks.ago", "ALLOW"),
    ("push", "git push origin feat/x", "ALLOW"),
    ("push force with lease", "git push --force-with-lease origin feat/x", "ALLOW"),
    (
        "push force if includes",
        "git push --force-with-lease --force-if-includes origin feat/x",
        "ALLOW",
    ),
    ("push dry run force", "git push --dry-run --force origin feat/x", "ALLOW"),
    ("push dry run delete", "git push --dry-run --delete origin feat/x", "ALLOW"),
    ("push plus option value", "git push -o +server-option origin feat/x", "ALLOW"),
    ("push force-looking option value", "git push -o -f origin feat/x", "ALLOW"),
    ("push force negated", "git push --force --no-force origin feat/x", "ALLOW"),
    ("search literal", "rg 'git reset --hard' docs", "ALLOW"),
    ("print literal", "printf '%s\\n' 'git clean -fd'", "ALLOW"),
    ("quoted substitution literal", "printf '%s' '$(git reset --hard)'", "ALLOW"),
    (
        "documentation heredoc",
        "cat <<'EOF'\ngit reset --hard\ngit push --force origin main\nEOF",
        "ALLOW",
    ),
    # Redirections are consumed by the shell, so they must neither hide a
    # destructive verb nor turn into a separator.
    ("destructive with stderr merge", "git reset --hard HEAD 2>&1", "DENY"),
    ("destructive with logfile", "git clean -fd > /tmp/gg.log 2>&1", "DENY"),
    ("destructive with devnull", "git stash drop 2>/dev/null", "DENY"),
    ("destructive with append", "git reflog expire --all >>/tmp/gg.log", "DENY"),
    ("operator glued to word", "git rm -f a2>/tmp/gg.log", "DENY"),
    ("redirection before verb", "git 2>&1 reset --hard HEAD", "DENY"),
    ("redirection before clean", "git >/dev/null 2>&1 clean -fd", "DENY"),
    ("both-streams operator before verb", "git &>out reset --hard HEAD", "DENY"),
    ("descriptor duplication before verb", "git >&2 clean -fd", "DENY"),
    ("detached redirection target", "git > out reset --hard HEAD", "DENY"),
    ("target before semicolon", "echo x >out;git reset --hard HEAD", "DENY"),
    ("target before and-and", "echo x >out&&git clean -fd", "DENY"),
    ("read-only with logfile", "git status > /tmp/gg.log 2>&1", "ALLOW"),
    ("read-only across a separator", "git status >out;git log --oneline -1", "ALLOW"),
    (
        "herestring then destructive",
        "git status <<<text\ngit reset --hard HEAD",
        "DENY",
    ),
    ("herestring on one line", "git log --oneline -1 <<<text", "ALLOW"),
    (
        "read-only process substitution",
        "diff <(git show a) <(git show b) 2>&1",
        "ALLOW",
    ),
    ("array assignment", "arr=(git reset --hard)", "ALLOW"),
    # Commands that were denied in real sessions although they never run git.
    (
        "command held in a variable",
        'B="uv run python3 scripts/pptx_builder.py"; $B generate_pptx --help 2>&1 | head',
        "ALLOW",
    ),
    (
        "quoted command variable",
        'SOFF=$(command -v soffice); "$SOFF" --headless --convert-to pdf x.pptx',
        "ALLOW",
    ),
    (
        "arithmetic expansion",
        "START=$(( ($(date +%s) - 3*24*3600) * 1000 )); echo $START",
        "ALLOW",
    ),
    (
        "search pattern ending in /git",
        'rg -n "textlint|dot_claude/rules/git" . --glob "!dot_claude/rules/git.md"',
        "ALLOW",
    ),
]


def decide(command: str, **payload_overrides) -> tuple[str, str]:
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "cwd": str(REPO_ROOT),
    }
    payload.update(payload_overrides)
    result = subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        check=False,
        text=True,
        timeout=5,
    )
    if result.returncode != 0:
        return "ERROR", result.stderr.strip()
    if not result.stdout.strip():
        return "ALLOW", ""
    output = json.loads(result.stdout)
    hook_output = output["hookSpecificOutput"]
    if hook_output["permissionDecision"] != "deny":
        return "ERROR", result.stdout.strip()
    return "DENY", hook_output["permissionDecisionReason"]


def main() -> int:
    failures = 0
    print(f"{'got':6} {'want':6} {'':4} case")
    print("-" * 78)

    for label, command, expected in CASES:
        actual, detail = decide(command)
        passed = actual == expected
        failures += 0 if passed else 1
        print(f"{actual:6} {expected:6} {('ok' if passed else 'FAIL'):4} {label}")
        if not passed:
            print(f"{'':18} command: {command!r}")
            if detail:
                print(f"{'':18} detail: {detail}")

    adapter_cases = [
        (
            "non-PreToolUse event",
            decide("git reset --hard", hook_event_name="PostToolUse")[0],
            "ALLOW",
        ),
        (
            "non-Bash tool",
            decide("git reset --hard", tool_name="Read")[0],
            "ALLOW",
        ),
    ]
    for label, actual, expected in adapter_cases:
        passed = actual == expected
        failures += 0 if passed else 1
        print(f"{actual:6} {expected:6} {('ok' if passed else 'FAIL'):4} {label}")

    malformed = subprocess.run(
        [sys.executable, str(HOOK)],
        input="{",
        capture_output=True,
        check=False,
        text=True,
        timeout=5,
    )
    malformed_passed = malformed.returncode == 0 and malformed.stdout == ""
    failures += 0 if malformed_passed else 1
    print(
        f"{'ALLOW' if malformed_passed else 'ERROR':6} {'ALLOW':6} "
        f"{('ok' if malformed_passed else 'FAIL'):4} malformed payload fails open"
    )

    reason_cases = [
        ("destructive deny lists the inspection steps", "git reset --hard", "git log -1 --format=%H -- <path>"),
        ("destructive deny offers the reversible routes", "git restore a.txt", "git restore --staged <path>"),
        ("forced worktree removal gets its own guidance", "git worktree remove --force /tmp/wt", "`--force` なしで再実行"),
        ("exemption write deny says to treat the repo as non-exempt", "git config hooks.gitguard.allow-default-branch-edit true", "除外なしとして扱って"),
    ]
    for label, command, needle in reason_cases:
        actual, detail = decide(command)
        passed = actual == "DENY" and needle in detail
        failures += 0 if passed else 1
        print(f"{actual:6} {'DENY':6} {('ok' if passed else 'FAIL'):4} {label}")
        if not passed and detail:
            print(f"{'':18} detail: {detail}")

    total = len(CASES) + len(adapter_cases) + len(reason_cases) + 1
    print("-" * 78)
    print(f"{total} cases, {failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
