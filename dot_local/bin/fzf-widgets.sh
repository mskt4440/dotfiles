# fzf widgets. Inside Rex (REX_BLOCK set), fzf opens in a centered floating panel
# over this pane's window; elsewhere it opens below the prompt.

# Run fzf in a Rex floating panel with the same arguments, stdin, stdout, and exit status.
# _FZF_REX_BOUNDS overrides the panel's [x, y, w, h] fractions for one call.
function _fzf-rex-panel() {
  if [[ -z "$REX_BLOCK" ]] || ! command -v rex >/dev/null 2>&1; then
    command fzf "$@"
    return
  fi

  local window dir block in= rc=2
  # Open the panel over this pane's window, not whichever window is active.
  window=$(rex block ls -s "$REX_BLOCK" --json 2>/dev/null |
    jq -r --arg b "$REX_BLOCK" '.blocks[] | select(.block_id == $b) | .window_id // empty')
  [[ -n "$window" ]] || { command fzf "$@"; return; }
  dir=$(mktemp -d) || return 2
  # A terminal stdin means the caller wants fzf's own walker (Ctrl-T, Alt-C); otherwise pass the input through.
  if [[ ! -t 0 ]]; then
    in="$dir/in"
    cat >"$in"
  fi
  # Start fzf without shell startup files; pass PATH and FZF_* so the caller's tools and options apply.
  block=$(jq -n --arg window "$window" --arg cwd "$PWD" --arg dir "$dir" --arg in "$in" \
      --arg bounds "${_FZF_REX_BOUNDS:-[0.1, 0.1, 0.8, 0.8]}" --args '{
      window_id: $window,
      bounds: ($bounds | fromjson),
      focus: true,
      layout: {block: {
        flavor: "com.superlogical.terminal.shell",
        label: "fzf",
        options: {
          shell: "none",
          command: (["/bin/sh", "-c",
            "d=$1 in=$2; shift 2; if [ -n \"$in\" ]; then fzf \"$@\" <\"$in\" >\"$d/out\"; else fzf \"$@\" >\"$d/out\"; fi; echo $? >\"$d/rc\"",
            "sh", $dir, $in] + $ARGS.positional),
          cwd: $cwd,
          env: ($ENV | with_entries(select(.key == "PATH" or (.key | startswith("FZF_"))))),
          exit: {on_completion: true, quick_exit_threshold_ms: 0}
        }
      }}
    }' -- "$@" | rex api call -s "$REX_BLOCK" session.new_layer - 2>/dev/null | jq -r '.block_ids[0] // empty')
  if [[ -n "$block" ]]; then
    rex wait "$block" >/dev/null 2>&1
    [[ -f "$dir/out" ]] && cat "$dir/out"
    [[ -f "$dir/rc" ]] && rc=$(<"$dir/rc")
  fi
  command rm -rf "$dir"
  return $rc
}

# Route fzf's own widgets (Ctrl-T, Ctrl-R, Alt-C) through the panel, as FZF_TMUX did under tmux.
# __fzfcmd comes from `fzf --zsh`, which .zshrc evaluates before sourcing this file.
if [[ -n "$REX_BLOCK" ]] && (( ${+functions[__fzfcmd]} )); then
  function __fzfcmd() { echo _fzf-rex-panel; }
fi

# fzf-ghq
function fzf-ghq() {
  local preview="bat --color=always --style=header,grid --line-range :80 $(ghq root)/{}/README.*"
  local -a opts=(--reverse --border --preview "$preview")
  [[ -n "$REX_BLOCK" ]] || opts=(--height 70% "${opts[@]}")

  local src=$(ghq list | _FZF_REX_BOUNDS='[0.1, 0.15, 0.8, 0.7]' _fzf-rex-panel "${opts[@]}")
  if [[ -n "$src" ]]; then
    BUFFER="cd $(ghq root)/$src"
    zle accept-line
  fi
  zle -R -c
}
zle -N fzf-ghq
bindkey '^g' fzf-ghq

# fzf-wt: fuzzy-select git worktree and cd into it
function fzf-wt() {
  local -a opts=(--reverse --border --ansi --header-lines=1
    --delimiter=$'\t' --with-nth=1,2
    --preview 'git -C {4} -c color.status=always status -sb; echo; git -C {4} -c color.ui=always log --oneline -5')
  [[ -n "$REX_BLOCK" ]] || opts=(--height 70% "${opts[@]}")

  local selected
  selected=$(git wt --json \
    | jq -r --arg home "$HOME" '
        def shorten:
          ((if . == $home then "~"
            elif startswith($home + "/") then "~/" + ltrimstr($home + "/")
            else . end)
           | split("/")) as $parts
          | if ($parts | length) <= 4
            then $parts | join("/")
            else ".../" + ($parts[-4:] | join("/"))
            end;

        (["BRANCH", "PATH", "HEAD"] | join("\t")),
        (.[]
         | [ (if .bare then "(bare)"
               elif ((.branch // "") == "") then "(detached)"
               else .branch end),
             (.path | shorten),
             .head,
             .path
           ] | join("\t"))
      ' \
    | _FZF_REX_BOUNDS='[0.1, 0.15, 0.8, 0.7]' _fzf-rex-panel "${opts[@]}" \
    | cut -f4)
  if [[ -n "$selected" ]]; then
    BUFFER="cd ${(q)selected}"
    zle accept-line
  else
    zle reset-prompt
  fi
}
zle -N fzf-wt
# zsh-autopair loads deferred and rebinds ^W to autopair-delete-word,
# so bind after deferred plugins have run.
if (( ${+functions[zsh-defer]} )); then
  zsh-defer bindkey '^w' fzf-wt
else
  bindkey '^w' fzf-wt
fi
