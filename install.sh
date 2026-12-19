#!/bin/sh
# Bootstrap this dotfiles repo on a new Mac.
# chezmoi and gh come from mise; mise itself comes from Homebrew.
set -eu

eval "$(/opt/homebrew/bin/brew shellenv)"
brew install mise
mise use -g chezmoi@latest gh@latest
export PATH="$HOME/.local/share/mise/shims:$PATH"

gh auth status >/dev/null 2>&1 || gh auth login

source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
chezmoi init --apply --force -S "$source_dir"

mise install
brew bundle --global
sheldon lock
