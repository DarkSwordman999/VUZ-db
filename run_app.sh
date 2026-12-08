#!/usr/bin/env bash
set -euo pipefail

app_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
if command -v python3 >/dev/null 2>&1; then
    exec python3 "$app_dir/app/gui.py" "$@"
fi
exec python "$app_dir/app/gui.py" "$@"
