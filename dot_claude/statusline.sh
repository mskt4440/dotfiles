#!/usr/bin/env bash
# ~/.claude/statusline.sh
# Claude Code statusLine command — Nerd Font + colored foreground.
# Input: JSON via stdin. See https://code.claude.com/docs/en/statusline.md

input=$(cat)

# --- ANSI helpers (foreground 256-color, no background) -------------------
c_reset=$'\e[0m'
c_dim=$'\e[38;5;240m'      # separator
c_model=$'\e[38;5;110m'    # soft blue
c_dir=$'\e[38;5;137m'      # dim tan (parent path)
c_dir_leaf=$'\e[38;5;222m' # bright tan (leaf dir, emphasized)
c_branch=$'\e[38;5;141m'   # purple
c_green=$'\e[38;5;76m'
c_orange=$'\e[38;5;208m'
c_red=$'\e[38;5;196m'

sep="${c_dim} | ${c_reset}"

# Nerd Font glyphs (UTF-8 literals; requires a Nerd Font in the terminal)
# Embedded as raw bytes so it works on macOS bash 3.2 (no \U support).
icon_model=$'\xf3\xb1\x9c\x99'   # U+F1719 nf-md-robot_outline
icon_ctx=$'\xf3\xb0\x93\x85'     # U+F04C5 nf-md-gauge (fixed)
icon_dir=$'\xef\x81\xbc'         # U+F07C  nf-fa-folder_open (matches zsh p10k)
icon_branch=$'\xee\x9c\xa5'      # U+E725  nf-dev-git_branch

# --- 1. Model (vendor + name + version; strip parenthetical suffix) -------
model=$(printf '%s' "$input" | jq -r '.model.display_name // empty' 2>/dev/null)
[ -z "$model" ] && model="unknown-model"
# Drop trailing " (...)" qualifier such as "(1M context)"
model="${model%% (*}"
# Prefix vendor if not already present
case "$model" in
    Anthropic*|Claude*) ;;
    *) model="Claude $model" ;;
esac

# --- 2. Context window ----------------------------------------------------
used_pct=$(printf '%s' "$input" | jq -r '.context_window.used_percentage // empty' 2>/dev/null)

if [ -n "$used_pct" ]; then
    used_pct_int=$(printf '%.0f' "$used_pct")
    [ "$used_pct_int" -lt 0 ]   && used_pct_int=0
    [ "$used_pct_int" -gt 100 ] && used_pct_int=100
    if   [ "$used_pct_int" -ge 80 ]; then ctx_color="$c_red"
    elif [ "$used_pct_int" -ge 50 ]; then ctx_color="$c_orange"
    else                                   ctx_color="$c_green"
    fi
    ctx_text="${used_pct_int}%"
else
    ctx_color="$c_dim"
    ctx_text="-"
fi

# --- 3. Working directory --------------------------------------------------
cwd=$(printf '%s' "$input" | jq -r '.cwd // .workspace.current_dir // empty' 2>/dev/null)
cwd_parent=""
cwd_leaf=""
if [ -n "$cwd" ]; then
    cwd_display="${cwd/#$HOME/\~}"
    depth=$(printf '%s' "$cwd_display" | tr -cd '/' | wc -c | tr -d ' ')
    if [ "$depth" -gt 4 ]; then
        cwd_display=".../$(printf '%s' "$cwd_display" | rev | cut -d'/' -f1-4 | rev)"
    fi
    # Split into parent + leaf for differential coloring.
    cwd_leaf="${cwd_display##*/}"
    if [ "$cwd_display" = "$cwd_leaf" ]; then
        cwd_parent=""
    else
        cwd_parent="${cwd_display%/*}/"
    fi
else
    cwd_leaf="-"
fi

# --- 4. Git branch ---------------------------------------------------------
git_branch=""
if [ -n "$cwd" ] && [ -d "$cwd" ]; then
    git_branch=$(git -C "$cwd" --no-optional-locks symbolic-ref --short HEAD 2>/dev/null)
    if [ -z "$git_branch" ]; then
        git_branch=$(git -C "$cwd" --no-optional-locks rev-parse --short HEAD 2>/dev/null)
    fi
fi

# --- Assemble --------------------------------------------------------------
out="${c_model}${icon_model} ${model}${c_reset}"
out="${out}${sep}${ctx_color}${icon_ctx} ${ctx_text}${c_reset}"
out="${out}${sep}${c_dir}${icon_dir} ${cwd_parent}${c_dir_leaf}${cwd_leaf}${c_reset}"
if [ -n "$git_branch" ]; then
    out="${out}${sep}${c_branch}${icon_branch} ${git_branch}${c_reset}"
fi

printf '%s\n' "$out"
