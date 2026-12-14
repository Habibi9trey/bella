#!/usr/bin/env bash
# Render build: runs on every deploy (see render.yaml).
# Render's free plan has no pre-deploy step, so migrations run here.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py ensure_admin
python manage.py purge_old_requests
