#!/bin/bash
# Run on a Debian worker after unpacking the application and model state.
set -euo pipefail

app=$1
state=$2
bucket=$3
worker=$(id -un)

sudo apt-get update -q
sudo apt-get install -y python3-venv libeccodes0 cron ca-certificates curl gnupg
if ! command -v gcloud >/dev/null; then
    curl -fsSL https://packages.cloud.google.com/apt/doc/apt-key.gpg |
        sudo gpg --dearmor --yes -o /usr/share/keyrings/cloud.google.gpg
    echo 'deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main' |
        sudo tee /etc/apt/sources.list.d/google-cloud-sdk.list >/dev/null
    sudo apt-get update -q
    sudo apt-get install -y google-cloud-cli
fi

python3 -m venv "$app/.venv"
version=$(tr -d '\r\n' < "$app/sklearn-version.txt")
"$app/.venv/bin/python" -m pip install -r "$app/requirements.txt" "scikit-learn==$version"

sudo timedatectl set-timezone America/Toronto
sudo tee /etc/cron.d/golden-hour >/dev/null <<EOF
PATH=/usr/local/bin:/usr/bin:/bin
GOLDEN_HOUR_DATA=$state
GOLDEN_HOUR_PUBLISH_BUCKET=$bucket
20 6 * * * $worker cd "$app" && .venv/bin/python scripts/refresh.py >> "$state/worker.log" 2>&1
40 12 * * * $worker cd "$app" && .venv/bin/python scripts/refresh.py >> "$state/worker.log" 2>&1
10 15 * * * $worker cd "$app" && .venv/bin/python scripts/refresh.py >> "$state/worker.log" 2>&1
10,30,50 14-22 * * * $worker cd "$app" && .venv/bin/python scripts/nowcast_once.py >> "$state/worker.log" 2>&1
55 12 * * * $worker cd "$app" && .venv/bin/python -m golden_hour.sunsethue fetch >> "$state/worker.log" 2>&1
15 3 * * * $worker find "$state/weather" -type f -name '[0-9]*' -mtime +14 -delete
20 3 * * * $worker find "$state/forecast" -type f -name '[0-9]*' -mtime +90 -delete
EOF
sudo systemctl enable --now cron
