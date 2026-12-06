FROM postgres:16

RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/backup
COPY ops/backup/backup.sh ops/backup/prune.py ./
RUN chmod +x backup.sh

# Scheduler: BACKUP_CRON is "MIN HOUR * * *" (e.g. "30 2 * * *" = daily 02:30
# container time). Only the minute and hour fields are honoured; each may be a
# number or "*". Checked once a minute; a failed run is logged and retried the
# next day, never killing the loop.
ENTRYPOINT ["/bin/bash", "-c", "\
set -fu; \
set -- $BACKUP_CRON; want_min=$1; want_hour=$2; \
echo \"backup scheduler: '$BACKUP_CRON', keep $BACKUP_KEEP\"; \
while true; do \
  now_min=$(date +%-M); now_hour=$(date +%-H); \
  if { [ \"$want_min\" = '*' ] || [ \"$want_min\" = \"$now_min\" ]; } && \
     { [ \"$want_hour\" = '*' ] || [ \"$want_hour\" = \"$now_hour\" ]; }; then \
    /opt/backup/backup.sh || echo 'backup run failed' >&2; \
    sleep 60; \
  fi; \
  sleep $((60 - $(date +%-S))); \
done"]
