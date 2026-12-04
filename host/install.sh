#!/usr/bin/env bash
# Install the PC side for your user: the EQ filter + the bridge, as systemd user services.
# Undo with: systemctl --user disable --now cyd-eq.service cyd-eq-filter.service
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
dest="$HOME/.config/cyd-media-remote"
mkdir -p "$dest" "$HOME/.config/systemd/user"
install -m 0644 "$here/cyd-eq.conf" "$dest/cyd-eq.conf"
install -m 0755 "$here/cyd-eq.py" "$dest/cyd-eq.py"
install -m 0644 "$here"/systemd/*.service "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
systemctl --user enable --now cyd-eq-filter.service cyd-eq.service
systemctl --user --no-pager status cyd-eq-filter.service cyd-eq.service | grep -E '●|Active'
