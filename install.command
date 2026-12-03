#!/bin/bash
set -u
cd -- "$(dirname -- "${BASH_SOURCE[0]}")" || exit 1
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
  echo "Install Python 3 for macOS from https://www.python.org/downloads/macos/ and reopen this installer."
  if [ -t 0 ]; then read -r -p "Press Return to close. "; fi
  exit 1
fi
python3 -B setup_moct.py "$@"
moct_status=$?
if [ -t 0 ] && [ "$#" -eq 0 ]; then read -r -p "Press Return to close. "; fi
exit "$moct_status"
