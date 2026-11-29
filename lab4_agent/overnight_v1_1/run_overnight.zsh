#!/bin/zsh
# Keep the study in the foreground. An explicit flag opts into Mac idle-sleep prevention.
set -eu
cd -- "${0:A:h}"
export PATH="$HOME/.local/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
typeset -a args
args=()
keep_awake=0
for item in "$@"; do
  if [[ "$item" == "--keep-awake" ]]; then
    keep_awake=1
  else
    args+=("$item")
  fi
done
if (( keep_awake )) && [[ "$OSTYPE" == darwin* ]] && (( $+commands[caffeinate] )); then
  exec caffeinate -i python3 -B -u overnight.py launch "${args[@]}"
fi
exec python3 -B -u overnight.py launch "${args[@]}"
