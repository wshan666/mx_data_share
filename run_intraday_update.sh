#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

log_file="$PWD/logs/intraday_update.log"
lock_file="/tmp/mx-data-copy-update.lock"
mkdir -p "$(dirname "$log_file")"

hhmm="$(date +%H:%M)"
session="manual_intraday"
skip_alert="--skip-alert"

if [[ "$hhmm" > "09:09" && "$hhmm" < "09:20" ]]; then
  session="preopen_0915"
elif [[ "$hhmm" > "09:19" && "$hhmm" < "09:25" ]]; then
  session="preopen_0920"
elif [[ "$hhmm" > "09:24" && "$hhmm" < "09:30" ]]; then
  session="preopen_0925"
elif [[ "$hhmm" > "09:29" && "$hhmm" < "09:40" ]]; then
  session="open_0931"
  skip_alert=""
elif [[ "$hhmm" > "09:39" && "$hhmm" < "09:50" ]]; then
  session="open_0935"
  skip_alert=""
elif [[ "$hhmm" > "09:54" && "$hhmm" < "10:10" ]]; then
  session="open_1000"
  skip_alert=""
elif [[ "$hhmm" > "14:24" && "$hhmm" < "14:40" ]]; then
  session="pm_1430"
elif [[ "$hhmm" > "14:39" && "$hhmm" < "14:55" ]]; then
  session="pm_1445"
elif [[ "$hhmm" > "14:59" && "$hhmm" < "15:15" ]]; then
  session="close_1505"
fi

{
  echo "[$(date '+%F %T')] [$session] start"
  if [[ -n "$skip_alert" ]]; then
    /usr/bin/flock -n "$lock_file" /usr/bin/python3 daily_update.py --force-today --session "$session" "$skip_alert"
  else
    /usr/bin/flock -n "$lock_file" /usr/bin/python3 daily_update.py --force-today --session "$session"
  fi
  echo "[$(date '+%F %T')] [$session] done"
} >>"$log_file" 2>&1


