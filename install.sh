#!/bin/bash
set -eu
cd "$(dirname "$0")"
/usr/bin/python3 -c 'from PySide6.QtWidgets import QSystemTrayIcon'
mkdir -p "$HOME/.local/share/applications" "$HOME/.config/autostart"
launcher="$HOME/.local/share/applications/plex-tray.desktop"
/usr/bin/python3 - <<'PY' > "$launcher"
from pathlib import Path
print(Path("plex-tray.desktop.in").read_text().replace("@APP_DIR@", str(Path.cwd())), end="")
PY
install -m644 "$launcher" "$HOME/.config/autostart/plex-tray.desktop"
