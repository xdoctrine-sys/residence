release: bash scripts/railway_setup.sh
web: gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
