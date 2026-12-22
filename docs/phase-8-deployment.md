# Phase 8: getting ready to deploy

This project is still a local learning project. These settings prepare it for deployment, but they do not publish the shop or configure a hosting company for you.

## Keep secrets out of the code

The production secret key, database password, and email password belong in your hosting provider's private environment-variable settings. Do not paste them into Python files, commit them to Git, or send them in chat.

To make a private key for a deployment, run this command in the project folder. It places the key in this Terminal window's environment and does not print it:

```zsh
export DJANGO_SECRET_KEY="$(.venv/bin/python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')"
```

For local learning, Django continues to use the clearly marked local-only key. In production mode (`DJANGO_DEBUG=False`), the project stops with an error if the production key, allowed domain, or SMTP email settings are missing.

## Deployment setup

Choose a hosting provider that supports Django, Python, HTTPS, environment variables, scheduled database backups, and persistent media storage. In its private settings, set values like these, replacing the examples with your actual domain and service details:

```text
DJANGO_DEBUG=False
DJANGO_SECRET_KEY=<private generated key>
DJANGO_ALLOWED_HOSTS=shop.example.tw,www.shop.example.tw
DJANGO_CSRF_TRUSTED_ORIGINS=https://shop.example.tw,https://www.shop.example.tw
DJANGO_SECURE_SSL_REDIRECT=True
DJANGO_DEFAULT_FROM_EMAIL=Soul in Archive <orders@your-domain.tw>
DJANGO_EMAIL_HOST=<your email provider SMTP host>
DJANGO_EMAIL_PORT=587
DJANGO_EMAIL_USER=<your email provider user>
DJANGO_EMAIL_PASSWORD=<private email password>
DJANGO_EMAIL_USE_TLS=True
```

Use your email provider's real SMTP host and sender address. Password reset emails will not reach customers until this is configured.

The local database stays SQLite. For a hosted store, PostgreSQL is available. Add these private settings in the hosting dashboard and install the production requirements file:

```text
DJANGO_DB_ENGINE=django.db.backends.postgresql
DJANGO_DB_NAME=<database name>
DJANGO_DB_USER=<database user>
DJANGO_DB_PASSWORD=<private database password>
DJANGO_DB_HOST=<database host>
DJANGO_DB_PORT=5432
```

```zsh
python -m pip install -r requirements-production.txt
```

Switching from SQLite to PostgreSQL does not automatically copy the current products, customers, orders, or uploaded images. Plan and verify a data transfer before changing the live database.

## Before each deployment

Run these from the project folder after installing dependencies and setting the deployment variables:

```zsh
python manage.py check --deploy
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py test catalog.tests
```

The `check --deploy` command reports settings that still need attention. The hosting provider should run the site using the WSGI server, for example:

```zsh
gunicorn config.wsgi:application
```

Configure the provider to route HTTPS traffic to that process. `DJANGO_SECURE_SSL_REDIRECT` is on by default when debug mode is off. HSTS is intentionally off until HTTPS has been confirmed. Only then set `DJANGO_SECURE_HSTS_SECONDS=31536000`. Do not enable the trusted-proxy setting unless the hosting provider documents that it removes outside-supplied forwarded headers.

With HSTS enabled, Django may still warn that subdomains and browser preload are not enabled. Only set `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS=True` if every subdomain is HTTPS-only. Add `DJANGO_SECURE_HSTS_PRELOAD=True` only if the whole domain is ready for the browser preload list; browsers can remember that choice for a long time.

The production static-file storage adds file fingerprints, so `collectstatic` is required for each production release. Configure the host or CDN to serve the generated `staticfiles/` directory. Product and profile uploads are separate from static files: use private, persistent media storage, and prevent uploaded files from being executed as code.

## Backups

For SQLite, make a database backup and a separate copy of the `media/` folder. One way to make a consistent SQLite backup on macOS is:

```zsh
mkdir -p backups
sqlite3 db.sqlite3 ".backup 'backups/store-$(date +%Y%m%d-%H%M%S).sqlite3'"
ditto media "backups/media-$(date +%Y%m%d-%H%M%S)"
```

The `backups/` folder is ignored by Git because it can contain private customer data. For PostgreSQL, use the hosting provider's automated backups and test restoring a backup before relying on it. Also back up the media storage. Keep backup access private and store a protected copy outside the website server.

## What is not finished

- No hosting provider, domain, HTTPS certificate, production email account, database, or media storage has been connected.
- The current SQLite data has not been migrated to PostgreSQL.
- Production settings and email delivery cannot be fully verified until the real hosting values are configured.
- The admin dashboard still relies on Django Admin permissions; create a named staff account for each administrator and do not share the superuser login.

