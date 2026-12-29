#!/bin/sh
# Try an installed Linux package as a normal user:  check_installed.sh COMMAND [PYTHON]
# Opens the app without a display, then in a real X11 window, and reads the add-on list
# over HTTPS with the certificates of this system. The ready packages run Python text with
# COMMAND -c; Nix has a separate PYTHON for that.
set -eu
app=$1
python=${2:-$app}
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
folder=$(dirname -- "$(readlink -f -- "$(command -v "$app")")")
if [ -w "$folder" ]; then echo "UYARI: $folder yazılabilir; salt okunur kurulum denenmiyor"; fi
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software timeout 300 "$app" --smoke-test
Xvfb :97 -screen 0 1440x1000x24 -ac -nolisten tcp &
display=$!
trap 'kill "$display"' EXIT
sleep 3
DISPLAY=:97 QT_QPA_PLATFORM=xcb timeout 300 "$app" --smoke-test
timeout 300 "$python" -c "$(cat "$here/installed_probe.py")"
