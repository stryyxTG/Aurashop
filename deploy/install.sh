#!/bin/bash
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo 'Run this installer as root.' >&2
    exit 1
fi

cd /opt/aurashop-ui
apt-get update
apt-get install -y python3-venv python3-dev build-essential
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/prepare_runtime.py

if [ ! -f .env ]; then
    install -m 600 .env.example .env
fi
chmod 600 .env

install -m 644 deploy/aurashop-ui.service /etc/systemd/system/aurashop-ui.service
systemctl daemon-reload

.venv/bin/python bot.py check

systemctl enable aurashop-ui
systemctl restart aurashop-ui
systemctl status aurashop-ui --no-pager
