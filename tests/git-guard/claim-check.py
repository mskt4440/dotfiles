#!/usr/bin/env python3
"""Check the claims git.md makes about git-guard against a hook implementation.

Usage: claim-check.py [hook-path]   (defaults to the installed hook)
Each case is phrased as the assertion the rule text makes.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

HOOK = (
    sys.argv[1]
    if len(sys.argv) > 1
    else os.path.expanduser("~/.local/bin/git-guard")
)
HOOK = os.path.abspath(os.path.expanduser(HOOK))
ROOT = tempfile.mkdtemp(prefix="bg-claim-")
PROJ = f"{ROOT}/repo"
WT = f"{PROJ}/wt-feat"
G = "git"
V = "commit -m x"


def build_rig() -> None:
    """main checkout on the default branch + a linked worktree on a feature
    branch, so the branch-sensitive claims have both contexts to check."""
    os.makedirs(PROJ)
    for args in (
        ["init", "-q", "-b", "main"],
        ["config", "user.email", "t@e.co"],
        ["config", "user.name", "t"],
        ["remote", "add", "origin", "https://example.com/x.git"],
    ):
        subprocess.run([G, *args], cwd=PROJ, check=True, capture_output=True)
    with open(f"{PROJ}/a.txt", "w") as fh:
        fh.write("a\n")
    for args in (
        ["add", "a.txt"],
        ["commit", "-qm", "init"],
        ["worktree", "add", "-q", "-b", "feat/x", WT],
        ["branch", "feat/unmerged"],
    ):
        subprocess.run([G, *args], cwd=PROJ, check=True, capture_output=True)
    # feat/unmerged gets a commit main does not contain.
    tree = subprocess.run([G, "rev-parse", "HEAD^{tree}"], cwd=PROJ, check=True, capture_output=True, text=True).stdout.strip()
    commit = subprocess.run([G, "commit-tree", tree, "-p", "HEAD", "-m", "unmerged"], cwd=PROJ, check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run([G, "update-ref", "refs/heads/feat/unmerged", commit], cwd=PROJ, check=True, capture_output=True)


build_rig()

# (claim, command, payload cwd, expected)
CASES = [
    # "`true` permits direct-to-main work; any other result requires a branch"
    ("cwd=worktree, no -C -> allow", f"{G} {V}", WT, "ALLOW"),
    ("cwd=main, no -C -> deny", f"{G} {V}", PROJ, "DENY"),
    ("cwd=worktree, push -u -> allow", f"{G} push -u origin feat/x", WT, "ALLOW"),
    ("push origin main -> deny", f"{G} -C {PROJ} push origin main", PROJ, "DENY"),
    ("read the exemption key -> allow", f"{G} -C {PROJ} config --get --type=bool hooks.gitguard.allow-default-branch-edit", PROJ, "ALLOW"),
    ("write the exemption key -> deny", f"{G} -C {PROJ} config hooks.gitguard.allow-default-branch-edit true", PROJ, "DENY"),
    # "name another working tree with `git -C <path>`; a literal `cd` resolves the
    # same way, a directory held in a variable does not"
    ("-C absolute -> allow", f"{G} -C {WT} {V}", PROJ, "ALLOW"),
    ("-C relative -> resolves", f"{G} -C wt-feat {V}", PROJ, "ALLOW"),
    ('-C "$VAR" -> deny', f'{G} -C "$WT" {V}', PROJ, "DENY"),
    ("literal cd to main -> deny", f"cd {PROJ} && {G} {V}", WT, "DENY"),
    ("literal cd to worktree -> allow", f"cd {WT} && {G} {V}", PROJ, "ALLOW"),
    ('cd "$VAR" -> deny', f'cd "$D" && {G} {V}', WT, "DENY"),
    # Destructive Operations: "`git branch -d` of a merged branch is not denied while `git tag -d` always is"
    ("branch -d -> allow", f"{G} branch -d feat/y", WT, "ALLOW"),
    # "`git-guard` allows it only when `refs/heads/<default-branch>` contains `refs/heads/<branch>`"
    ("branch -d of an unmerged branch -> deny", f"{G} branch -d feat/unmerged", WT, "DENY"),
    ("tag -d -> deny", f"{G} tag -d v1", WT, "DENY"),
    # harmless commands must stay allowed
    ("quoted git text -> allow", f'rg "{G} commit" {PROJ}', WT, "ALLOW"),
    ("read-only status -> allow", f"{G} status", PROJ, "ALLOW"),
    ("commit message containing cd -> allow", f'{G} commit -m "cd elsewhere"', WT, "ALLOW"),
]

env = dict(os.environ, CLAUDE_PROJECT_DIR=PROJ)
failures = 0
print(f"{'got':6} {'want':6} {'':4} claim")
print("-" * 74)
for claim, cmd, cwd, expected in CASES:
    payload = {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": cwd}
    p = subprocess.run(
        [sys.executable, HOOK],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        cwd=PROJ,
    )
    out = p.stdout.strip()
    got = (
        "ALLOW"
        if not out
        else json.loads(out)["hookSpecificOutput"]["permissionDecision"].upper()
    )
    ok = got == expected
    if not ok:
        failures += 1
    print(f"{got:6} {expected:6} {('ok' if ok else 'FAIL'):4} {claim}")
    if not ok:
        print(f"{'':18} cmd: {cmd}")
print("-" * 74)
print(f"{len(CASES)} claims, {failures} mismatched")
subprocess.run([G, "worktree", "prune"], cwd=PROJ, capture_output=True)
shutil.rmtree(ROOT, ignore_errors=True)
sys.exit(1 if failures else 0)
