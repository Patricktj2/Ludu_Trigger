#!/bin/bash

set -euo pipefail

MAPPE="/home/gruppe11/backup"
DATO=$(date +%Y-%m-%d_%H%M)
FIL="$MAPPE/antiludodb_$DATO.sql.gz"
BACKUP_PI="antiludobackup@10.141.35.94" #Midlertidig ip

mkdir -p "$MAPPE"
pg_dump -h localhost -U antiludo antiludodb | gzip > "$FIL"
chmod 600 "$FIL"

scp -i /home/gruppe11/.ssh/backup_key -o BatchMode=yes "$FIL" "$BACKUP_PI:antiludo/" \
  || echo "ADVARSEL: kopi til backup-Pi fejlede"

find "$MAPPE" -name "antiludodb_*.sql.gz" -mtime +7 -delete

echo "$(date): backup gemt i $FIL ($(du -h "$FIL" | cut -f1))"
