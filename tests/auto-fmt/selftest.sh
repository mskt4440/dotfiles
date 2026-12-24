#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
CLAUDE_HOOK=${1:-"$REPO_ROOT/dot_claude/hooks/executable_auto-fmt.sh"}
TEMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/auto-fmt.XXXXXX")
TEMP_DIR=$(cd "$TEMP_DIR" && pwd -P)
BIN_DIR="$TEMP_DIR/bin"
FORMAT_LOG="$TEMP_DIR/format.log"
REAL_JQ=$(command -v jq)
PASSED=0

trap 'rm -rf "$TEMP_DIR"' EXIT
mkdir -p "$BIN_DIR"
ln -s "$REAL_JQ" "$BIN_DIR/jq"

make_stub() {
  local name=$1
  cat >"$BIN_DIR/$name" <<'EOF'
#!/bin/sh
printf '%s %s\n' "${0##*/}" "$*" >>"$FORMAT_LOG"
exit "${FORMAT_EXIT:-0}"
EOF
  chmod +x "$BIN_DIR/$name"
}

clear_formatters() {
  rm -f "$BIN_DIR/terraform" "$BIN_DIR/uvx" "$BIN_DIR/biome"
  : >"$FORMAT_LOG"
}

payload() {
  "$REAL_JQ" -nc --arg tool "$1" --arg path "$2" \
    '{hook_event_name:"PostToolUse",tool_name:$tool,tool_input:{file_path:$path}}'
}

run_hook() {
  local tool=$1
  local file_path=$2
  local formatter_exit=${3:-0}
  payload "$tool" "$file_path" |
    PATH="$BIN_DIR:/usr/bin:/bin" \
      FORMAT_LOG="$FORMAT_LOG" \
      FORMAT_EXIT="$formatter_exit" \
      /bin/bash "$CLAUDE_HOOK"
}

assert_log() {
  local label=$1
  local expected=$2
  local actual
  actual=$(cat "$FORMAT_LOG")
  if [[ "$actual" != "$expected" ]]; then
    printf 'FAIL %s\n  expected: %q\n  actual:   %q\n' \
      "$label" "$expected" "$actual" >&2
    exit 1
  fi
  PASSED=$((PASSED + 1))
  printf 'ok   %s\n' "$label"
}

clear_formatters
make_stub terraform
TF_FILE="$TEMP_DIR/main.tf"
: >"$TF_FILE"
run_hook Edit "$TF_FILE"
assert_log "Terraform file uses terraform fmt" "terraform fmt $TF_FILE"

clear_formatters
make_stub uvx
PY_FILE="$TEMP_DIR/main.py"
: >"$PY_FILE"
run_hook Write "$PY_FILE"
assert_log "Python file uses uvx ruff format" "uvx ruff format $PY_FILE"

for extension in ts tsx js jsx json; do
  clear_formatters
  make_stub biome
  JS_FILE="$TEMP_DIR/main.$extension"
  : >"$JS_FILE"
  run_hook Edit "$JS_FILE"
  assert_log ".$extension file uses biome format" \
    "biome format --write $JS_FILE"
done

clear_formatters
make_stub biome
TXT_FILE="$TEMP_DIR/main.txt"
: >"$TXT_FILE"
run_hook Edit "$TXT_FILE"
assert_log "unsupported extension is ignored" ""

clear_formatters
make_stub uvx
run_hook Read "$PY_FILE"
assert_log "non-edit tool is ignored" ""

clear_formatters
make_stub uvx
run_hook Edit "$TEMP_DIR/missing.py"
assert_log "missing file is ignored" ""

clear_formatters
run_hook Edit "$PY_FILE"
assert_log "missing formatter is ignored" ""

clear_formatters
make_stub biome
run_hook Edit "$TEMP_DIR/main.js" 1
assert_log "formatter failure does not block" \
  "biome format --write $TEMP_DIR/main.js"

clear_formatters
printf '{' |
  PATH="$BIN_DIR:/usr/bin:/bin" FORMAT_LOG="$FORMAT_LOG" /bin/bash "$CLAUDE_HOOK"
assert_log "malformed payload fails open" ""

printf '%s cases, 0 failed\n' "$PASSED"
