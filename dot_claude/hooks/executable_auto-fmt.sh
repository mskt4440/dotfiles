#!/usr/bin/env bash
# PostToolUse hook: auto-format edited files based on extension.
# Supported: .tf (terraform fmt), .py (ruff format), .ts/.tsx/.js/.jsx/.json (biome format)
set -euo pipefail

INPUT=$(cat 2>/dev/null) || exit 0
TOOL_NAME=$(printf '%s' "$INPUT" | jq -r '.tool_name // empty' 2>/dev/null) || exit 0

case "$TOOL_NAME" in
  Edit|Write) ;;
  *) exit 0 ;;
esac

FILE_PATH=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty' 2>/dev/null) || exit 0
[[ -n "$FILE_PATH" && -f "$FILE_PATH" ]] || exit 0

case "$FILE_PATH" in
  *.tf)
    command -v terraform &>/dev/null || exit 0
    terraform fmt "$FILE_PATH" 2>/dev/null || true
    ;;
  *.py)
    command -v uvx &>/dev/null || exit 0
    uvx ruff format "$FILE_PATH" 2>/dev/null || true
    ;;
  *.ts|*.tsx|*.js|*.jsx|*.json)
    command -v biome &>/dev/null || exit 0
    biome format --write "$FILE_PATH" 2>/dev/null || true
    ;;
esac
