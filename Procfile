web: gunicorn MyDemo.wsgi:application --config gunicorn.conf.py
release: python manage.py migrate --noinput && python manage.py seed_roles && python manage.py collectstatic --noinput
