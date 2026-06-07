# FMS Deployment Notes

## Required environment variables

Set these on the server before running Django:

```bash
DJANGO_DEBUG=False
DJANGO_SECRET_KEY=replace-with-a-long-random-secret
DJANGO_ALLOWED_HOSTS=your-domain.com,server-ip
DJANGO_CSRF_TRUSTED_ORIGINS=https://your-domain.com
DJANGO_SECURE_SSL_REDIRECT=True
DJANGO_SESSION_COOKIE_SECURE=True
DJANGO_CSRF_COOKIE_SECURE=True
DJANGO_USE_X_FORWARDED_PROTO=True
```

If the final domain and all subdomains are permanently HTTPS-only, also set:

```bash
DJANGO_SECURE_HSTS_SECONDS=31536000
DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS=True
DJANGO_SECURE_HSTS_PRELOAD=True
```

## Server commands

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py check
python manage.py check --deploy
daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

Serve `staticfiles/` and `media/` with the web server/reverse proxy in production.

## Data backup

Before any production import/reset operation, copy `db.sqlite3` to a timestamped backup file. The existing command below deletes operational data except users and imports opening inventory from the `All Remains` sheet:

```bash
python manage.py reset_inventory_from_all_remains "/path/to/PE-Fishery.xlsx"
```
