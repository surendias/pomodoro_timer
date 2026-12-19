#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
SERVICE_DIR="$HOME/.config/systemd/user"
mkdir -p "$SERVICE_DIR"

python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/python" -m pip install --upgrade pip
"$APP_DIR/.venv/bin/python" -m pip install -r "$APP_DIR/requirements.txt"

cat > "$SERVICE_DIR/pomodoro-web.service" <<EOF
[Unit]
Description=Pomodoro timer for home Wi-Fi
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/.venv/bin/python $APP_DIR/web_server.py
Restart=on-failure
RestartSec=3

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
systemctl --user enable --now pomodoro-web.service
chmod +x "$APP_DIR/run-web" "$APP_DIR/show-phone-access" "$APP_DIR/run-pomodoro"
printf '\nPhone timer service is running. Pairing details:\n'
"$APP_DIR/.venv/bin/python" "$APP_DIR/show_phone_access.py"
