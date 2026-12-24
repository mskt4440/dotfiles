#!/usr/bin/env python3
"""Regression tests for git-guard default-branch protections.

Builds a throwaway repo (main) + linked worktree (feat/x) under a temp dir,
feeds the hook PreToolUse payloads, and checks each decision against its
expectation. Prints a table and exits
non-zero if any expectation fails. Touches nothing outside its temp dir.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

CHEZMOI = os.path.expanduser("~/.local/share/chezmoi")
SHARED = os.path.expanduser("~/.local/bin/git-guard")
SOURCE = os.path.join(CHEZMOI, "dot_local/bin/executable_git-guard")
NEW = sys.argv[1] if len(sys.argv) > 1 else SHARED if os.path.exists(SHARED) else SOURCE
NEW = os.path.abspath(os.path.expanduser(NEW))
G = "git"


def sh(cmd: list[str], cwd: str) -> None:
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True)


def build_rig(root: str) -> tuple[str, str]:
    proj = os.path.join(root, "repo")
    os.makedirs(proj)
    sh([G, "init", "-q", "-b", "main"], proj)
    sh([G, "config", "user.email", "t@e.co"], proj)
    sh([G, "config", "user.name", "t"], proj)
    sh([G, "remote", "add", "origin", "https://example.com/x.git"], proj)
    with open(os.path.join(proj, "a.txt"), "w") as fh:
        fh.write("a\n")
    # `*.local` is ignored, `keep.local` is tracked despite the pattern, and
    # AGENTS.md is excluded only through .git/info/exclude.
    with open(os.path.join(proj, ".gitignore"), "w") as fh:
        fh.write("*.local\n")
    with open(os.path.join(proj, "keep.local"), "w") as fh:
        fh.write("k\n")
    with open(os.path.join(proj, ".git", "info", "exclude"), "a") as fh:
        fh.write("AGENTS.md\n")
    sh([G, "add", "a.txt", ".gitignore"], proj)
    sh([G, "add", "-f", "keep.local"], proj)
    sh([G, "commit", "-qm", "init"], proj)
    # Stands in for a fetched origin/main, so `merge --ff-only origin/main` is a sync.
    sh([G, "update-ref", "refs/remotes/origin/main", "HEAD"], proj)
    wt = os.path.join(proj, "wt-feat")
    sh([G, "worktree", "add", "-q", "-b", "feat/x", wt], proj)
    sh([G, "commit", "-q", "--allow-empty", "-m", "feat"], wt)
    return proj, wt


def reason(hook: str, payload: dict, project_dir: str) -> str:
    env = dict(os.environ, CLAUDE_PROJECT_DIR=project_dir)
    p = subprocess.run(
        [sys.executable, hook],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        cwd=project_dir,
    )
    try:
        return json.loads(p.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
    except Exception:
        return ""


def decide(hook: str, payload: dict, project_dir: str) -> str:
    env = dict(os.environ, CLAUDE_PROJECT_DIR=project_dir)
    p = subprocess.run(
        [sys.executable, hook],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        cwd=project_dir,
    )
    if p.returncode != 0:
        return f"CRASH({p.stderr.strip()[:60]})"
    out = p.stdout.strip()
    if not out:
        return "ALLOW"
    try:
        return json.loads(out)["hookSpecificOutput"]["permissionDecision"].upper()
    except Exception:
        return f"BADJSON({out[:40]})"


def main() -> int:
    root = tempfile.mkdtemp(prefix="bg-selftest-")
    try:
        proj, wt = build_rig(root)
        V = "commit -m x"
        K = "hooks.gitguard.allow-default-branch-edit"

        # (label, payload, project_dir, expected_new)
        cases: list[tuple[str, dict, str, str]] = []

        def bash(label, command, expected, project_dir=proj, cwd=None):
            ti = {"command": command}
            payload = {"tool_name": "Bash", "tool_input": ti}
            if cwd:
                payload["cwd"] = cwd
            cases.append((label, payload, project_dir, expected))

        def tool(label, tool_name, file_path, expected, project_dir=proj):
            cases.append(
                (
                    label,
                    {"tool_name": tool_name, "tool_input": {"file_path": file_path}},
                    project_dir,
                    expected,
                )
            )

        def patch(label, lines, expected, project_dir=proj):
            cases.append(
                (
                    label,
                    {
                        "tool_name": "apply_patch",
                        "tool_input": {"command": "\n".join(lines)},
                        "cwd": project_dir,
                    },
                    project_dir,
                    expected,
                )
            )

        # --- ref-advancing verbs on the default branch ------------------
        bash("bare commit on main", f"{G} {V}", "DENY")
        bash("commit via -C on main", f"{G} -C {proj} {V}", "DENY")
        bash(
            "commit --amend on main", f"{G} -C {proj} commit --amend --no-edit", "DENY"
        )
        bash("merge on main", f"{G} -C {proj} merge --no-ff feat/x", "DENY")
        bash(
            "ff-only merge of a feature on main",
            f"{G} -C {proj} merge --ff-only feat/x",
            "DENY",
        )
        bash(
            "ff-only sync to origin/main",
            f"{G} -C {proj} merge --ff-only origin/main",
            "ALLOW",
        )
        bash("rebase --continue on main", f"{G} -C {proj} rebase --continue", "DENY")
        bash("plain rebase on main", f"{G} -C {proj} rebase side", "ALLOW")
        bash("push origin main", f"{G} -C {proj} push origin main", "DENY")
        bash("push refspec to main", f"{G} -C {wt} push origin HEAD:main", "DENY")
        bash("push --all", f"{G} -C {wt} push --all origin", "DENY")
        bash("bare push without upstream is left to git", f"{G} -C {wt} push", "ALLOW")
        bash("commit with stderr merged", f"{G} {V} 2>&1", "DENY")
        bash("commit with logfile", f"{G} {V} > {root}/v.log 2>&1", "DENY")
        bash(
            "commit after a for keyword",
            f"for f in a; do {G} -C {proj} {V}; done",
            "DENY",
        )
        bash("nice flag value before git", f"nice -n 10 {G} {V}", "DENY")
        bash("chezmoi source tree is exempt", f"{G} {V}", "ALLOW", project_dir=CHEZMOI)

        # --- the same verbs on a feature branch -------------------------
        bash("commit on worktree via -C", f"{G} -C {wt} {V}", "ALLOW")
        bash(
            "commit --amend on worktree",
            f"{G} -C {wt} commit --amend --no-edit",
            "ALLOW",
        )
        bash("push -u feature branch", f"{G} -C {wt} push -u origin feat/x", "ALLOW")
        bash("push refspec to feature", f"{G} -C {wt} push origin HEAD:feat/x", "ALLOW")
        bash("-c flag before verb", f"{G} -c core.pager=cat -C {wt} {V}", "ALLOW")
        bash(
            "cd-looking commit message",
            f'{G} -C {wt} commit -m "cd elsewhere"',
            "ALLOW",
        )
        bash(
            "here-doc message",
            f"{G} -C {wt} commit --allow-empty -F - <<EOF\nmsg\nEOF",
            "ALLOW",
        )
        bash("read-only status on main", f"{G} -C {proj} status", "ALLOW")
        bash("unknown subcommand is not classified", f"{G} -C {proj} lg -5", "ALLOW")
        bash("git wt is allowed", f"{G} wt feat/x", "ALLOW")

        # --- resolving the target directory -----------------------------
        bash("payload cwd = worktree", f"{G} {V}", "ALLOW", cwd=wt)
        bash("payload cwd = main", f"{G} {V}", "DENY", cwd=proj)
        bash("literal cd to main", f"cd {proj} && {G} {V}", "DENY", cwd=wt)
        bash("literal cd to worktree", f"cd {wt} && {G} {V}", "ALLOW", cwd=proj)
        bash("relative cd to worktree", f"cd wt-feat && {G} {V}", "ALLOW", cwd=proj)
        bash("cd after the verb", f"{G} {V} && cd {proj}", "ALLOW", cwd=wt)
        bash("cd into a subshell group", f"(cd {proj} && {G} {V})", "DENY", cwd=wt)
        bash("cd to a missing directory", f"cd {wt}/typo; {G} {V}", "DENY", cwd=wt)
        bash("cd through a variable", f'cd "$D" && {G} {V}', "DENY", cwd=wt)
        bash("popd", f"popd && {G} {V}", "DENY", cwd=wt)
        bash("cd then absolute -C", f"cd {proj} && {G} -C {wt} {V}", "ALLOW")
        bash("relative -C", f"{G} -C wt-feat {V}", "ALLOW")
        bash("-C applies relative to the previous -C", f"{G} -C {wt} -C .. {V}", "DENY")
        bash("-C through a variable", f'{G} -C "$WT" {V}', "DENY")
        bash("--git-dir selector", f"{G} --git-dir={proj}/.git {V}", "DENY", cwd=wt)
        bash("GIT_DIR selector", f"GIT_DIR={proj}/.git {G} {V}", "DENY", cwd=wt)

        # --- the exemption key ------------------------------------------
        bash(
            "exemption read via --get",
            f"{G} -C {proj} config --get --type=bool {K}",
            "ALLOW",
        )
        bash("exemption read via subcommand", f"{G} -C {proj} config get {K}", "ALLOW")
        bash("exemption write", f"{G} -C {proj} config {K} true", "DENY")
        bash(
            "exemption write via subcommand",
            f"{G} -C {proj} config set {K} true",
            "DENY",
        )
        bash("exemption unset", f"{G} -C {proj} config --unset {K}", "DENY")
        bash(
            "exemption write hidden behind --file",
            f"{G} -C {proj} config --file get {K} true",
            "DENY",
        )
        bash(
            "exemption read then write",
            f"{G} -C {proj} config --get {K} && {G} -C {proj} config {K} false",
            "DENY",
        )

        # --- Edit/Write paths -------------------------------------------
        tool("Write to guard's own file", "Write", NEW, "DENY")
        tool("Edit a file on main", "Edit", os.path.join(proj, "a.txt"), "DENY")
        tool("Edit a file on the worktree", "Edit", os.path.join(wt, "a.txt"), "ALLOW")
        tool("Edit .git/config", "Edit", os.path.join(proj, ".git", "config"), "DENY")

        # --- ignored paths on the default branch -------------------------
        tool(
            "Edit a file excluded via info/exclude on main",
            "Edit",
            os.path.join(proj, "AGENTS.md"),
            "ALLOW",
        )
        tool(
            "Write a new gitignored file on main",
            "Write",
            os.path.join(proj, "sub", "new.local"),
            "ALLOW",
        )
        tool(
            "Edit a tracked file that matches an ignore pattern on main",
            "Edit",
            os.path.join(proj, "keep.local"),
            "DENY",
        )
        tool(
            "Write a new untracked, not ignored file on main",
            "Write",
            os.path.join(proj, "CLAUDE.md"),
            "DENY",
        )
        tool(
            "Edit info/exclude itself on main",
            "Edit",
            os.path.join(proj, ".git", "info", "exclude"),
            "ALLOW",
        )
        patch(
            "Codex patch adds an ignored file on main",
            ["*** Begin Patch", "*** Add File: AGENTS.md", "+x", "*** End Patch"],
            "ALLOW",
        )
        patch(
            "Codex patch moves a tracked file to an ignored path on main",
            [
                "*** Begin Patch",
                "*** Update File: a.txt",
                "*** Move to: a.local",
                "@@",
                " a",
                "*** End Patch",
            ],
            "DENY",
        )
        patch(
            "Codex patch edits main",
            [
                "*** Begin Patch",
                "*** Update File: a.txt",
                "@@",
                "-a",
                "+b",
                "*** End Patch",
            ],
            "DENY",
        )
        patch(
            "Codex patch edits worktree",
            ["*** Begin Patch", "*** Add File: b.txt", "+b", "*** End Patch"],
            "ALLOW",
            project_dir=wt,
        )
        patch(
            "Codex patch move on main",
            [
                "*** Begin Patch",
                "*** Update File: a.txt",
                "*** Move to: moved.txt",
                "@@",
                " a",
                "*** End Patch",
            ],
            "DENY",
        )
        patch(
            "Codex patch cannot edit shared guard",
            [
                "*** Begin Patch",
                "*** Update File: dot_local/bin/executable_git-guard",
                "@@",
                " old",
                "+new",
                "*** End Patch",
            ],
            "DENY",
            project_dir=CHEZMOI,
        )
        patch(
            "Codex patch cannot edit Codex registration",
            [
                "*** Begin Patch",
                "*** Update File: dot_codex/hooks.json",
                "@@",
                " old",
                "+new",
                "*** End Patch",
            ],
            "DENY",
            project_dir=CHEZMOI,
        )
        patch(
            "Codex patch may edit Claude registration",
            [
                "*** Begin Patch",
                "*** Update File: dot_claude/settings.json",
                "@@",
                " old",
                "+new",
                "*** End Patch",
            ],
            "ALLOW",
            project_dir=CHEZMOI,
        )
        tool(
            "Claude cannot edit Claude registration",
            "Edit",
            os.path.join(CHEZMOI, "dot_claude", "settings.json"),
            "DENY",
            project_dir=CHEZMOI,
        )
        tool(
            "Claude may edit Codex registration",
            "Edit",
            os.path.join(CHEZMOI, "dot_codex", "hooks.json"),
            "ALLOW",
            project_dir=CHEZMOI,
        )

        failures = 0
        print(f"{'got':6} {'want':6} {'':4} case")
        print("-" * 78)
        for label, payload, project_dir, expected in cases:
            actual = decide(NEW, payload, project_dir)
            ok = actual == expected
            if not ok:
                failures += 1
            print(f"{actual:6} {expected:6} {('ok' if ok else 'FAIL'):4} {label}")
        # The edit denial names the exclude file to use for a clone-local file.
        edit_reason = reason(
            NEW,
            {
                "tool_name": "Write",
                "tool_input": {"file_path": os.path.join(proj, "CLAUDE.md")},
            },
            proj,
        )
        exclude = os.path.realpath(os.path.join(proj, ".git", "info", "exclude"))
        ok = exclude in edit_reason and "追跡済みのファイル" in edit_reason
        commit_reason = reason(
            NEW, {"tool_name": "Bash", "tool_input": {"command": f"{G} {V}"}}, proj
        )
        ok_commit = "info/exclude" not in commit_reason and bool(commit_reason)
        for label, passed in (
            ("edit denial names the info/exclude path", ok),
            ("commit denial carries no info/exclude hint", ok_commit),
        ):
            if not passed:
                failures += 1
            state = "ok" if passed else "FAIL"
            print(f"{'-':6} {'-':6} {state:4} {label}")
        print("-" * 78)
        print(f"{len(cases) + 2} cases, {failures} failed")
        return 1 if failures else 0
    finally:
        subprocess.run(
            [G, "worktree", "prune"],
            cwd=os.path.join(root, "repo"),
            capture_output=True,
            text=True,
        )
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
