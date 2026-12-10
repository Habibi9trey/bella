release: python manage.py migrate --noinput
web: gunicorn config.wsgi --workers 2 --access-logfile -
