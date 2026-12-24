#!/bin/bash
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo 'Run this installer as root.' >&2
    exit 1
fi

cd /opt/aurashop-ui
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

if [ ! -f .env ]; then
    install -m 600 .env.example .env
fi
chmod 600 .env

install -m 644 deploy/aurashop-ui.service /etc/systemd/system/aurashop-ui.service
systemctl daemon-reload

if ! .venv/bin/python -c 'from shopbot.config import load_settings; raise SystemExit(0 if load_settings().token else 1)'; then
    echo 'Fill BOT_TOKEN and ADMIN_IDS in /opt/aurashop-ui/.env first.'
    echo 'Then run: systemctl enable --now aurashop-ui'
    exit 0
fi

systemctl enable aurashop-ui
systemctl restart aurashop-ui
systemctl status aurashop-ui --no-pager
