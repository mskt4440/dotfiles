#!/bin/sh
# Bootstrap this dotfiles repo on a new machine (macOS or Linux).
# chezmoi and gh come from mise; mise itself comes from Homebrew on
# macOS and from the official installer on Linux.
set -eu

case "$(uname -s)" in
Darwin)
  if [ -x /opt/homebrew/bin/brew ]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  else
    eval "$(/usr/local/bin/brew shellenv)"
  fi
  brew install mise
  ;;
Linux)
  if ! command -v mise >/dev/null 2>&1; then
    curl -fsSL https://mise.run | sh
  fi
  export PATH="$HOME/.local/bin:$PATH"
  ;;
*)
  echo "unsupported OS: $(uname -s)" >&2
  exit 1
  ;;
esac

mise use -g chezmoi@latest gh@latest
export PATH="$HOME/.local/share/mise/shims:$PATH"

gh auth status >/dev/null 2>&1 || gh auth login

source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
chezmoi init --apply --force -S "$source_dir"

mise install
if [ "$(uname -s)" = Darwin ]; then
  brew bundle --global
fi
sheldon lock
