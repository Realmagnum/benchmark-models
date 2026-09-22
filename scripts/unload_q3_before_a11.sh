#!/usr/bin/env bash
set -euo pipefail
HOST=srv-test.ts.rmg7.com
KEY="$HOME/.ssh/id_srv_test"
ssh -o BatchMode=yes -o ConnectTimeout=10 -i "$KEY" admin@"$HOST" 'powershell.exe -NoProfile -NonInteractive -Command "Get-NetTCPConnection -LocalPort 11200 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { Stop-Process -Id \$_ -Force }"'
for i in $(seq 1 20); do
  if ! ssh -o BatchMode=yes -o ConnectTimeout=5 -i "$KEY" admin@"$HOST" 'powershell.exe -NoProfile -NonInteractive -Command "if (Get-NetTCPConnection -LocalPort 11200 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"'; then
    sleep 2
  else
    echo 'Q3 endpoint unloaded: port 11200 is free'
    exit 0
  fi
done
echo 'ERROR: Q3 endpoint still listening on port 11200' >&2
exit 1
