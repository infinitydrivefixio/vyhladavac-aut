#!/bin/bash
# Inštalácia na Linuxe (napr. Linux Mint). Spusti: bash instaluj.sh
set -e
cd "$(dirname "$0")"
sudo apt-get update && sudo apt-get install -y python3-venv python3-pip
python3 -m venv venv
venv/bin/pip install --upgrade pip
venv/bin/pip install -r poziadavky.txt
sudo venv/bin/python -m playwright install-deps chromium
venv/bin/python -m playwright install chromium
venv/bin/python fb_auta.py prihlasenie
RIADOK="@reboot sleep 60 && cd $(pwd) && venv/bin/python fb_auta.py >> log.txt 2>&1"
( crontab -l 2>/dev/null | grep -v "fb_auta.py" ; echo "$RIADOK" ) | crontab -
venv/bin/python fb_auta.py test
nohup venv/bin/python fb_auta.py >> log.txt 2>&1 &
echo "HOTOVO – prezerač beží. V nastaveniach napájania vypni uspávanie."
