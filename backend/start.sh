#!/bin/sh
# Starts the backend. A mounted folder for uploads belongs to root at first, so root hands it over
# and then goes on as an ordinary user. Started as an ordinary user, that part is skipped.
set -e

if [ "$(id -u)" = 0 ]; then
  folder="${UPLOAD_FOLDER:-/tmp/uploads}"
  mkdir -p "$folder"
  chown appuser:appgroup "$folder"
  exec setpriv --reuid=appuser --regid=appgroup --init-groups --no-new-privs sh "$0"
fi

# "exec" makes gunicorn the first process, so it hears when the container is asked to stop.
exec gunicorn run:app \
  --worker-class gevent \
  --workers "${WEB_CONCURRENCY:-2}" \
  --bind "0.0.0.0:${PORT:-5000}" \
  --timeout 120 \
  --graceful-timeout 25 \
  --keep-alive 5 \
  --access-logfile - \
  --error-logfile -
