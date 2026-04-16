#!/bin/sh
set -eu

python manage.py collectstatic --noinput --settings woofer_web.settings_prod

exec gunicorn woofer_web.wsgi:application \
  --bind 0.0.0.0:${PORT:-8001} \
  --workers ${GUNICORN_WORKERS:-2} \
  --timeout ${GUNICORN_TIMEOUT:-60} \
  --env DJANGO_SETTINGS_MODULE=woofer_web.settings_prod
