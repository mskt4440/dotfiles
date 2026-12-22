#!/usr/bin/env python3
"""Regression tests for the shared package-management PreToolUse guard."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
HOOK = (
    Path(sys.argv[1]).expanduser().resolve()
    if len(sys.argv) > 1
    else REPO_ROOT / "dot_local/bin/executable_package-management-guard"
)

CASES = [
    ("pip install", "pip install requests", "DENY"),
    ("versioned pip install", "/usr/local/bin/pip3.13 install ruff", "DENY"),
    ("python -m pip install", "python3 -m pip install requests", "DENY"),
    ("wrapped pip install", "sudo -u root python -m pip install requests", "DENY"),
    (
        "break system packages",
        "python3 -m pip install --break-system-packages requests",
        "DENY",
    ),
    ("npm global suffix", "npm install -g prettier", "DENY"),
    ("npm global prefix", "npm --global install prettier", "DENY"),
    ("npm location global", "npm --location=global i prettier", "DENY"),
    ("pnpm global", "pnpm add --global prettier", "DENY"),
    ("yarn global", "yarn global add prettier", "DENY"),
    ("bun global", "bun install -g prettier", "DENY"),
    ("gem install", "gem install bundler", "DENY"),
    ("pipx install", "pipx install ruff", "DENY"),
    ("uv tool install", "uv --quiet tool install ruff", "DENY"),
    ("brew install", "brew install ruff", "DENY"),
    ("brew uninstall", "/opt/homebrew/bin/brew --debug uninstall ruff", "DENY"),
    ("mise install", "mise install node@lts", "DENY"),
    ("mise uninstall", "mise -C /tmp uninstall node@20", "DENY"),
    ("mise use", "mise use node@lts", "DENY"),
    ("mise use alias", "mise u node@lts", "DENY"),
    (
        "uv pip system install",
        "uv pip install --system requests",
        "DENY",
    ),
    (
        "uv pip system sync",
        "uv pip sync --system requirements.txt",
        "DENY",
    ),
    (
        "uv system environment",
        "UV_SYSTEM_PYTHON=1 uv pip install requests",
        "DENY",
    ),
    ("chained command", "printf ok && npm i -g prettier", "DENY"),
    ("shell runner", "bash -c 'pip install requests'", "DENY"),
    ("shell runner options", "bash -lc 'gem install bundler'", "DENY"),
    ("mise exec", "mise exec -- pip install requests", "DENY"),
    (
        "xargs replacement",
        "printf requests | xargs -I{} pip install {}",
        "DENY",
    ),
    (
        "xargs max args",
        "printf requests | xargs -n 1 pip install",
        "DENY",
    ),
    ("command substitution", "printf '%s' \"$(pip install requests)\"", "DENY"),
    ("backtick substitution", "value=`gem install bundler`", "DENY"),
    ("process substitution", "cat <(pipx install ruff)", "DENY"),
    ("line continuation", "npm install \\\n  --global prettier", "DENY"),
    ("grouped command", "{ printf ok; pip3 install requests; }", "DENY"),
    ("function body", "setup() { npm install -g prettier; }", "DENY"),
    ("project npm install", "npm install prettier", "ALLOW"),
    ("npm ci", "npm ci", "ALLOW"),
    ("uv pip install", "uv pip install requests", "ALLOW"),
    (
        "disabled uv system environment",
        "UV_SYSTEM_PYTHON=0 uv pip install requests",
        "ALLOW",
    ),
    ("uv add", "uv add requests", "ALLOW"),
    ("uv tool run", "uv tool run ruff check .", "ALLOW"),
    ("pip download", "pip download requests", "ALLOW"),
    ("pip package named install", "pip show install", "ALLOW"),
    ("pipx run", "pipx run ruff check .", "ALLOW"),
    ("gem list", "gem list", "ALLOW"),
    ("brew info", "brew info ruff", "ALLOW"),
    ("brew package named install", "brew info install", "ALLOW"),
    ("mise list", "mise ls", "ALLOW"),
    ("mise exec project install", "mise exec -- npm install prettier", "ALLOW"),
    ("search literal", "rg 'pip install' docs", "ALLOW"),
    ("quoted substitution literal", "printf '%s' '$(pip install requests)'", "ALLOW"),
    ("print literal", "printf '%s\\n' 'npm install -g prettier'", "ALLOW"),
    ("python argument literal", "python3 script.py 'pip install requests'", "ALLOW"),
    (
        "documentation heredoc",
        "cat <<'EOF'\npip install requests\nnpm install -g prettier\nEOF",
        "ALLOW",
    ),
]


def decide(command: str) -> tuple[str, str]:
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "cwd": str(REPO_ROOT),
    }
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
    print("-" * 72)

    for label, command, expected in CASES:
        actual, detail = decide(command)
        passed = actual == expected
        failures += 0 if passed else 1
        print(f"{actual:6} {expected:6} {('ok' if passed else 'FAIL'):4} {label}")
        if not passed:
            print(f"{'':18} command: {command!r}")
            if detail:
                print(f"{'':18} detail: {detail}")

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

    print("-" * 72)
    print(f"{len(CASES) + 1} cases, {failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
