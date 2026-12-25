#!/bin/sh
# Bootstrap this dotfiles repo on a new machine (macOS or Linux).
# chezmoi and gh come from mise; mise itself comes from Homebrew on
# macOS and from the official installer on Linux. The dotfiles are
# fetched by chezmoi init into the default source directory
# (~/.local/share/chezmoi), so this script needs no prior clone and
# can be piped from curl. Unpushed local changes are not applied.
# On Linux, node needs libatomic; without sudo, ask an admin to
# install it first (see README).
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

chezmoi init --apply https://github.com/mskt4440/dotfiles.git

# gcloud's install script runs CLOUDSDK_PYTHON, so python goes first.
mise install python
mise install
# chezmoi init ran the apm script before mise installed apm, and chezmoi
# does not rerun a run_onchange script that exited 0, so deploy the skills
# and rules here from the lockfile that chezmoi placed.
apm install -g --frozen
apm compile -g
if [ "$(uname -s)" = Darwin ]; then
  brew bundle --global
fi
sheldon lock
