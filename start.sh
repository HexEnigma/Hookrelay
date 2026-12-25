#!/bin/sh
set -e

python manage.py migrate --noinput

celery -A config worker --loglevel=info --concurrency=1 &
WORKER_PID=$!

celery -A config beat --loglevel=info --schedule=/tmp/celerybeat-schedule &
BEAT_PID=$!

gunicorn config.wsgi:application \
  --bind 0.0.0.0:${PORT:-10000} \
  --workers 1 --timeout 60 --access-logfile - &
GUNICORN_PID=$!

trap "kill -TERM $WORKER_PID $BEAT_PID $GUNICORN_PID 2>/dev/null; wait; exit 0" TERM INT

wait $GUNICORN_PID