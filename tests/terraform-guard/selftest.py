#!/usr/bin/env python3
"""Regression tests for the shared Terraform PreToolUse guard."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
HOOK = (
    Path(sys.argv[1]).expanduser().resolve()
    if len(sys.argv) > 1
    else REPO_ROOT / "dot_local/bin/executable_terraform-guard"
)

CASES = [
    ("apply", "terraform apply", "DENY"),
    ("destroy", "terraform destroy", "DENY"),
    ("apply destroy option", "terraform apply -destroy", "DENY"),
    (
        "chdir apply",
        "terraform -chdir=./environments/prod apply plan.tfplan",
        "DENY",
    ),
    ("absolute terraform", "/opt/homebrew/bin/terraform destroy", "DENY"),
    ("environment wrapper", "env TF_IN_AUTOMATION=1 terraform apply", "DENY"),
    ("sudo wrapper", "sudo -u root terraform destroy", "DENY"),
    ("chained command", "printf ok && terraform apply", "DENY"),
    ("shell runner", "bash -lc 'terraform destroy'", "DENY"),
    ("mise exec", "mise exec -- terraform apply", "DENY"),
    (
        "xargs replacement",
        "printf prod | xargs -I{} terraform -chdir={} apply",
        "DENY",
    ),
    (
        "xargs max args",
        "printf prod | xargs -n 1 terraform apply",
        "DENY",
    ),
    ("command substitution", "printf '%s' \"$(terraform apply)\"", "DENY"),
    ("backtick substitution", "value=`terraform destroy`", "DENY"),
    ("process substitution", "cat <(terraform apply)", "DENY"),
    ("line continuation", "terraform \\\n  apply", "DENY"),
    ("grouped command", "{ printf ok; terraform destroy; }", "DENY"),
    ("function body", "deploy() { terraform apply; }", "DENY"),
    ("plan", "terraform plan", "ALLOW"),
    ("destroy plan", "terraform plan -destroy", "ALLOW"),
    ("format", "terraform fmt -check", "ALLOW"),
    ("validate", "terraform validate", "ALLOW"),
    ("search literal", "rg 'terraform apply' docs", "ALLOW"),
    ("print literal", "printf '%s\\n' 'terraform destroy'", "ALLOW"),
    (
        "python argument literal",
        "python3 script.py 'terraform apply'",
        "ALLOW",
    ),
    (
        "documentation heredoc",
        "cat <<'EOF'\nterraform apply\nterraform destroy\nEOF",
        "ALLOW",
    ),
]

TEST_HOME = "/tmp/terraform-guard-home"
REAL_CREDENTIAL_VARIABLES = (
    "AWS_PROFILE",
    "AWS_DEFAULT_PROFILE",
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_SESSION_TOKEN",
)
EMULATOR = (
    "AWS_ENDPOINT_URL=https://127.0.0.1:9297 "
    "AWS_SHARED_CREDENTIALS_FILE=~/.aws/emulator/9297/emulator_credentials "
    "AWS_CONFIG_FILE=~/.aws/emulator/9297/config"
)

# (label, command, hook process environment overrides, expected)
EMULATOR_CASES = [
    ("emulator apply", f"{EMULATOR} terraform apply -auto-approve", {}, "ALLOW"),
    (
        "emulator destroy via env and $HOME",
        "env AWS_ENDPOINT_URL=https://127.0.0.1:9297/ "
        "AWS_SHARED_CREDENTIALS_FILE=$HOME/.aws/emulator/9297/emulator_credentials "
        'AWS_CONFIG_FILE="${HOME}/.aws/emulator/9297/config" '
        "terraform -chdir=infra destroy -auto-approve",
        {},
        "ALLOW",
    ),
    (
        "emulator absolute paths",
        "AWS_ENDPOINT_URL=https://127.0.0.1:4566 "
        f"AWS_SHARED_CREDENTIALS_FILE={TEST_HOME}/.aws/emulator/4566/emulator_credentials "
        f"AWS_CONFIG_FILE={TEST_HOME}/.aws/emulator/4566/config "
        "terraform apply",
        {},
        "ALLOW",
    ),
    (
        "inherited profile removed with env -u",
        f"env -u AWS_PROFILE {EMULATOR} terraform apply",
        {"AWS_PROFILE": "prod"},
        "ALLOW",
    ),
    (
        "inherited keys cleared with env -i",
        f"env -i {EMULATOR} terraform apply",
        {"AWS_ACCESS_KEY_ID": "AKIAEXAMPLE", "AWS_SECRET_ACCESS_KEY": "x"},
        "ALLOW",
    ),
    (
        "emulator after chained command",
        f"printf ok && {EMULATOR} terraform apply",
        {},
        "ALLOW",
    ),
    (
        "inherited profile not removed",
        f"{EMULATOR} terraform apply",
        {"AWS_PROFILE": "prod"},
        "DENY",
    ),
    (
        "inherited session token partly removed",
        f"env -u AWS_ACCESS_KEY_ID {EMULATOR} terraform apply",
        {"AWS_ACCESS_KEY_ID": "AKIAEXAMPLE", "AWS_SESSION_TOKEN": "x"},
        "DENY",
    ),
    (
        "profile in command",
        f"AWS_PROFILE=prod {EMULATOR} terraform apply",
        {},
        "DENY",
    ),
    (
        "access key in command",
        f"{EMULATOR} AWS_ACCESS_KEY_ID=AKIAEXAMPLE terraform apply",
        {},
        "DENY",
    ),
    (
        "port mismatch",
        "AWS_ENDPOINT_URL=https://127.0.0.1:9297 "
        "AWS_SHARED_CREDENTIALS_FILE=~/.aws/emulator/9298/emulator_credentials "
        "AWS_CONFIG_FILE=~/.aws/emulator/9297/config terraform apply",
        {},
        "DENY",
    ),
    (
        "endpoint missing",
        "AWS_SHARED_CREDENTIALS_FILE=~/.aws/emulator/9297/emulator_credentials "
        "AWS_CONFIG_FILE=~/.aws/emulator/9297/config terraform apply",
        {},
        "DENY",
    ),
    (
        "endpoint localhost",
        EMULATOR.replace("127.0.0.1", "localhost") + " terraform apply",
        {},
        "DENY",
    ),
    (
        "endpoint http",
        EMULATOR.replace("https://", "http://") + " terraform apply",
        {},
        "DENY",
    ),
    (
        "config file missing",
        "AWS_ENDPOINT_URL=https://127.0.0.1:9297 "
        "AWS_SHARED_CREDENTIALS_FILE=~/.aws/emulator/9297/emulator_credentials "
        "terraform apply",
        {},
        "DENY",
    ),
    (
        "credentials file outside emulator directory",
        "AWS_ENDPOINT_URL=https://127.0.0.1:9297 "
        "AWS_SHARED_CREDENTIALS_FILE=~/.aws/credentials "
        "AWS_CONFIG_FILE=~/.aws/emulator/9297/config terraform apply",
        {},
        "DENY",
    ),
    (
        "exported in earlier segment",
        "export " + EMULATOR + "; terraform apply",
        {},
        "DENY",
    ),
    ("assignments before sudo", f"{EMULATOR} sudo terraform apply", {}, "DENY"),
    (
        "assignments outside shell runner",
        f"{EMULATOR} bash -c 'terraform apply'",
        {},
        "DENY",
    ),
]


def decide(
    command: str,
    *,
    tool_name: str = "Bash",
    env_overrides: dict[str, str] | None = None,
) -> tuple[str, str]:
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": tool_name,
        "tool_input": {"command": command},
        "cwd": str(REPO_ROOT),
    }
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in REAL_CREDENTIAL_VARIABLES
    }
    env["HOME"] = TEST_HOME
    env.update(env_overrides or {})
    result = subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        check=False,
        env=env,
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

    cases = [(label, command, {}, expected) for label, command, expected in CASES]
    for label, command, env_overrides, expected in cases + EMULATOR_CASES:
        actual, detail = decide(command, env_overrides=env_overrides)
        passed = actual == expected
        failures += 0 if passed else 1
        print(f"{actual:6} {expected:6} {('ok' if passed else 'FAIL'):4} {label}")
        if not passed:
            print(f"{'':18} command: {command!r}")
            if detail:
                print(f"{'':18} detail: {detail}")

    non_bash, detail = decide("terraform apply", tool_name="Read")
    non_bash_passed = non_bash == "ALLOW"
    failures += 0 if non_bash_passed else 1
    print(
        f"{non_bash:6} {'ALLOW':6} "
        f"{('ok' if non_bash_passed else 'FAIL'):4} non-Bash tool is ignored"
    )
    if detail and not non_bash_passed:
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
    print(f"{len(CASES) + len(EMULATOR_CASES) + 2} cases, {failures} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
