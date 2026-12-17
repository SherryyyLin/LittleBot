#!/bin/zsh
# Run the server from the directory that contains this launcher.
cd "${0:A:h}" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v python3 >/dev/null; then
  echo 'Please install Python 3 first.'
  read -k 1
  exit 1
fi
exec python3 -B serve.py --open
