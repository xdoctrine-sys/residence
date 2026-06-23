#!/usr/bin/env bash
set -o errexit

echo "Running Railway setup..."

python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py create_admin_from_env

echo "Railway setup completed."
