#!/usr/bin/env python3
"""Regression tests for merged branch deletion (remote and local) and the
default-branch denial guidance."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
HOOK = (
    os.path.abspath(os.path.expanduser(sys.argv[1]))
    if len(sys.argv) > 1
    else os.path.join(REPO_ROOT, "dot_local/bin/executable_git-guard")
)
G = "git"


def sh(command: list[str], cwd: str) -> str:
    result = subprocess.run(
        command,
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def build_rig(root: str) -> tuple[str, dict[str, str]]:
    remote = os.path.join(root, "remote.git")
    repo = os.path.join(root, "repo")
    sh([G, "init", "-q", "--bare", remote], root)
    sh([G, "symbolic-ref", "HEAD", "refs/heads/main"], remote)
    os.makedirs(repo)
    sh([G, "init", "-q", "-b", "main"], repo)
    sh([G, "config", "user.email", "test@example.invalid"], repo)
    sh([G, "config", "user.name", "git-guard test"], repo)

    with open(os.path.join(repo, "base.txt"), "w", encoding="utf-8") as handle:
        handle.write("base\n")
    sh([G, "add", "base.txt"], repo)
    sh([G, "commit", "-qm", "base"], repo)

    sh([G, "switch", "-qc", "docs/merged"], repo)
    with open(os.path.join(repo, "merged.txt"), "w", encoding="utf-8") as handle:
        handle.write("merged\n")
    sh([G, "add", "merged.txt"], repo)
    sh([G, "commit", "-qm", "merged"], repo)
    merged_oid = sh([G, "rev-parse", "HEAD"], repo)
    sh([G, "switch", "-q", "main"], repo)
    sh([G, "merge", "--ff-only", "docs/merged"], repo)

    sh([G, "switch", "-qc", "docs/unmerged"], repo)
    with open(os.path.join(repo, "unmerged.txt"), "w", encoding="utf-8") as handle:
        handle.write("unmerged\n")
    sh([G, "add", "unmerged.txt"], repo)
    sh([G, "commit", "-qm", "unmerged"], repo)
    unmerged_oid = sh([G, "rev-parse", "HEAD"], repo)
    sh([G, "switch", "-q", "main"], repo)
    main_oid = sh([G, "rev-parse", "HEAD"], repo)

    sh([G, "remote", "add", "origin", remote], repo)
    sh([G, "push", "-q", "origin", "main", "docs/merged", "docs/unmerged"], repo)
    sh([G, "fetch", "-q", "origin"], repo)
    sh([G, "remote", "set-head", "origin", "main"], repo)
    # A tag that resolves ahead of a same-named, unmerged branch.
    sh([G, "branch", "docs/shadow", unmerged_oid], repo)
    sh([G, "tag", "docs/shadow", main_oid], repo)
    return repo, {
        "main": main_oid,
        "merged": merged_oid,
        "unmerged": unmerged_oid,
    }


def build_defaultless_rig(root: str, remote_name: str | None) -> str:
    """A repo whose default branch is `trunk`, with `docs/merged` merged into
    it. `trunk` is pushed by URL before the remote is added, so no
    remote-tracking ref exists and no default branch can be resolved."""
    name = remote_name or "local"
    repo = os.path.join(root, f"{name}-repo")
    os.makedirs(repo)
    sh([G, "init", "-q", "-b", "trunk"], repo)
    sh([G, "config", "user.email", "test@example.invalid"], repo)
    sh([G, "config", "user.name", "git-guard test"], repo)
    sh([G, "commit", "-q", "--allow-empty", "-m", "base"], repo)
    sh([G, "switch", "-qc", "docs/merged"], repo)
    sh([G, "commit", "-q", "--allow-empty", "-m", "merged"], repo)
    sh([G, "switch", "-q", "trunk"], repo)
    sh([G, "merge", "-q", "--ff-only", "docs/merged"], repo)
    if remote_name:
        remote = os.path.join(root, f"{name}-remote.git")
        sh([G, "init", "-q", "--bare", remote], root)
        sh([G, "symbolic-ref", "HEAD", "refs/heads/trunk"], remote)
        sh([G, "push", "-q", remote, "trunk"], repo)
        sh([G, "remote", "add", remote_name, remote], repo)
    return repo


def build_env_worktrees(root: str, repo: str) -> tuple[str, str]:
    """A `sandbox` worktree with `feat/env` merged into it and
    `feat/env-unmerged` not, plus a detached worktree at the same tip."""
    sandbox = os.path.join(root, "sandbox-wt")
    detached = os.path.join(root, "detached-wt")
    sh([G, "worktree", "add", "-q", "-b", "sandbox", sandbox, "main"], repo)
    sh([G, "switch", "-qc", "feat/env"], sandbox)
    sh([G, "commit", "-q", "--allow-empty", "-m", "env"], sandbox)
    sh([G, "switch", "-qc", "feat/env-unmerged"], sandbox)
    sh([G, "commit", "-q", "--allow-empty", "-m", "env unmerged"], sandbox)
    sh([G, "switch", "-q", "sandbox"], sandbox)
    sh([G, "merge", "-q", "--ff-only", "feat/env"], sandbox)
    sh([G, "worktree", "add", "-q", "--detach", detached, "sandbox"], repo)
    return sandbox, detached


def decide(command: str, repo: str) -> tuple[str, str]:
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "cwd": repo,
    }
    result = subprocess.run(
        [sys.executable, HOOK],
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
    return hook_output["permissionDecision"].upper(), hook_output[
        "permissionDecisionReason"
    ]


def delete_command(repo: str, branch: str, expected_oid: str) -> str:
    return (
        f"{G} -C {repo} push "
        f"--force-with-lease=refs/heads/{branch}:{expected_oid} "
        f"origin :refs/heads/{branch}"
    )


def main() -> int:
    root = tempfile.mkdtemp(prefix="git-guard-remote-delete-")
    try:
        repo, oid = build_rig(root)
        defaultless_repo = build_defaultless_rig(root, "origin")
        upstream_only_repo = build_defaultless_rig(root, "upstream")
        local_only_repo = build_defaultless_rig(root, None)
        sandbox_wt, detached_wt = build_env_worktrees(root, repo)
        cases = [
            (
                "merged branch, plain --delete",
                f"{G} -C {repo} push origin --delete docs/merged",
                "ALLOW",
            ),
            (
                "merged branch, short -d",
                f"{G} -C {repo} push origin -d docs/merged",
                "ALLOW",
            ),
            (
                "merged branch, delete refspec",
                f"{G} -C {repo} push origin :refs/heads/docs/merged",
                "ALLOW",
            ),
            (
                "merged branch, lease form",
                delete_command(repo, "docs/merged", oid["merged"]),
                "ALLOW",
            ),
            (
                "merged branch with 2>&1",
                f"{G} -C {repo} push origin --delete docs/merged 2>&1",
                "ALLOW",
            ),
            (
                "unmerged branch",
                f"{G} -C {repo} push origin --delete docs/unmerged",
                "DENY",
            ),
            (
                "unmerged branch, lease form",
                delete_command(repo, "docs/unmerged", oid["unmerged"]),
                "DENY",
            ),
            (
                "default branch",
                f"{G} -C {repo} push origin --delete main",
                "DENY",
            ),
            (
                "remote without fetched refs",
                f"{G} -C {repo} push upstream --delete docs/merged",
                "DENY",
            ),
            (
                "dynamic branch",
                f'{G} -C {repo} push origin --delete "$BRANCH"',
                "DENY",
            ),
            (
                "merged and unmerged together",
                f"{G} -C {repo} push origin --delete docs/merged docs/unmerged",
                "DENY",
            ),
            (
                "local merged branch, -d",
                f"{G} -C {repo} branch -d docs/merged",
                "ALLOW",
            ),
            (
                "local unmerged branch, -d",
                f"{G} -C {repo} branch -d docs/unmerged",
                "DENY",
            ),
            (
                "local unmerged branch, --delete",
                f"{G} -C {repo} branch --delete docs/unmerged",
                "DENY",
            ),
            (
                "local branch shadowed by a merged tag",
                f"{G} -C {repo} branch -d docs/shadow",
                "DENY",
            ),
            (
                "local branch delete outside any default-branch check",
                f"{G} -C {repo} branch -dr origin/docs/unmerged",
                "ALLOW",
            ),
            (
                "local branch that does not exist",
                f"{G} -C {repo} branch -d docs/none",
                "ALLOW",
            ),
            (
                "dynamic local branch",
                f'{G} -C {repo} branch -d "$BRANCH"',
                "DENY",
            ),
            (
                "local branch merged into the checked-out environment branch",
                f"{G} -C {sandbox_wt} branch -d feat/env",
                "ALLOW",
            ),
            (
                "environment-merged branch from the default checkout",
                f"{G} -C {repo} branch -d feat/env",
                "DENY",
            ),
            (
                "environment-merged branch from a detached HEAD",
                f"{G} -C {detached_wt} branch -d feat/env",
                "DENY",
            ),
            (
                "environment-merged branch after cd into its worktree",
                f"cd {sandbox_wt} && {G} branch -d feat/env",
                "DENY",
            ),
            (
                "environment-merged branch with a backgrounded cd",
                f"cd {sandbox_wt} & {G} branch -d feat/env",
                "DENY",
            ),
            (
                "environment-merged branch after a chained switch",
                f"{G} -C {sandbox_wt} switch -q feat/env-unmerged && "
                f"{G} -C {sandbox_wt} branch -d feat/env",
                "DENY",
            ),
            (
                "environment-merged branch with a backgrounded switch after it",
                f"{G} -C {sandbox_wt} branch -d feat/env & "
                f"{G} -C {sandbox_wt} switch -q feat/env-unmerged",
                "DENY",
            ),
            (
                "environment-merged branch piped into a later command",
                f"{G} -C {sandbox_wt} branch -d feat/env | cat",
                "DENY",
            ),
            (
                "branch outside the checked-out environment branch",
                f"{G} -C {sandbox_wt} branch -d feat/env-unmerged",
                "DENY",
            ),
            (
                "local branch delete with a remote but no resolvable default",
                f"{G} -C {defaultless_repo} branch -d docs/merged",
                "DENY",
            ),
            (
                "local branch delete in a repo without a remote",
                f"{G} -C {local_only_repo} branch -d docs/merged",
                "ALLOW",
            ),
            (
                "force refspec with 2>&1",
                f"{G} -C {repo} push origin +refs/heads/main:refs/heads/main 2>&1",
                "DENY",
            ),
        ]

        failures = 0
        print(f"{'got':6} {'want':6} {'':4} case")
        print("-" * 78)
        for label, command, expected in cases:
            actual, detail = decide(command, repo)
            passed = actual == expected
            failures += 0 if passed else 1
            print(f"{actual:6} {expected:6} {('ok' if passed else 'FAIL'):4} {label}")
            if not passed and detail:
                print(f"{'':18} detail: {detail}")

        reason_cases = [
            (
                "unmerged local delete names the full ref",
                f"{G} -C {repo} branch -d docs/unmerged",
                "refs/heads/docs/unmerged",
            ),
            (
                "unresolvable default points to remote set-head",
                f"{G} -C {defaultless_repo} branch -d docs/merged",
                f"fetch origin && {G} -C {os.path.realpath(defaultless_repo)} "
                "remote set-head origin --auto",
            ),
            (
                "chained environment delete asks for a standalone call",
                f"{G} -C {sandbox_wt} status && {G} -C {sandbox_wt} branch -d feat/env",
                "単独で実行",
            ),
            (
                "unresolvable default without origin asks to keep the branch",
                f"{G} -C {upstream_only_repo} branch -d docs/merged",
                "branchを残して",
            ),
            (
                "merge on main points to pull or --ff-only",
                f"{G} -C {repo} merge docs/unmerged",
                "git pull",
            ),
            (
                "commit on main points to the managing-git-worktrees skill",
                f"{G} -C {repo} commit -m x",
                "managing-git-worktrees skill",
            ),
        ]
        for label, command, needle in reason_cases:
            actual, detail = decide(command, repo)
            passed = actual == "DENY" and needle in detail
            failures += 0 if passed else 1
            print(f"{actual:6} {'DENY':6} {('ok' if passed else 'FAIL'):4} {label}")
            if not passed and detail:
                print(f"{'':18} detail: {detail}")

        delete_result = subprocess.run(
            [
                G,
                "push",
                f"--force-with-lease=refs/heads/docs/merged:{oid['merged']}",
                "origin",
                ":refs/heads/docs/merged",
            ],
            cwd=repo,
            capture_output=True,
            check=False,
            text=True,
        )
        remote_after_delete = sh(
            [G, "ls-remote", "--heads", "origin", "refs/heads/docs/merged"],
            repo,
        )
        execution_passed = delete_result.returncode == 0 and remote_after_delete == ""
        failures += 0 if execution_passed else 1
        print(
            f"{'ALLOW' if execution_passed else 'ERROR':6} {'ALLOW':6} "
            f"{('ok' if execution_passed else 'FAIL'):4} "
            "canonical command deletes remote ref"
        )
        if not execution_passed and delete_result.stderr.strip():
            print(f"{'':18} detail: {delete_result.stderr.strip()}")

        # The recovery the denial names must run as written on the unfetched repo.
        recovery_rc = 0
        for step in (
            ["fetch", "-q", "origin"],
            ["remote", "set-head", "origin", "--auto"],
        ):
            if recovery_rc == 0:
                recovery_rc = subprocess.run(
                    [G, "-C", defaultless_repo, *step], capture_output=True, check=False
                ).returncode
        after_decision, after_detail = decide(
            f"{G} -C {defaultless_repo} branch -d docs/merged", repo
        )
        recovery_passed = recovery_rc == 0 and after_decision == "ALLOW"
        failures += 0 if recovery_passed else 1
        print(
            f"{after_decision:6} {'ALLOW':6} "
            f"{('ok' if recovery_passed else 'FAIL'):4} "
            "merged branch delete is allowed after the set-head recovery"
        )
        if not recovery_passed and after_detail:
            print(f"{'':18} detail: {after_detail}")

        total = len(cases) + len(reason_cases) + 2
        print("-" * 78)
        print(f"{total} cases, {failures} failed")
        return 1 if failures else 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
