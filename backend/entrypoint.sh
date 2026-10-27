#!/bin/bash

echo "Waiting for postgres..."
echo "Waiting for postgres..."

while ! nc -z ${POSTGRES_HOST} ${POSTGRES_PORT}; do
  sleep 0.1
done

echo "PostgreSQL started"

if [[ "$WEB" = 1 ]]
then
echo "Migrating database"
python manage.py migrate --settings=$DJANGO_SETTINGS_MODULE
python manage.py collectstatic --clear --noinput
fi
exec gosu appuser:appuser "$@"
