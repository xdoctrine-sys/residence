#!/usr/bin/env bash
set -o errexit

echo "Starting Railway Django app..."

if [ -f "/opt/venv/bin/activate" ]; then
  source /opt/venv/bin/activate
fi

python manage.py migrate --noinput
python manage.py create_admin_from_env

exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000}
