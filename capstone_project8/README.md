# NetPulse Django: Hands-on 8

This is an independent Django implementation of the NetPulse scenario. It does not import the earlier FastAPI/React projects or their databases, and it does not monitor real devices. Its local SQLite database is `db.sqlite3`.

## Setup

From this directory, using Python 3.11 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 127.0.0.1:8085
```

On Windows PowerShell, activate with `.\.venv\Scripts\Activate.ps1` instead. Select the `.venv` interpreter in VS Code. This is a local development configuration: `DEBUG` is enabled and the fallback secret key is not suitable for production. A deployment needs a private `DJANGO_SECRET_KEY` and appropriate production settings.

Open http://127.0.0.1:8085/ for the overview, http://127.0.0.1:8085/devices/ for inventory, and http://127.0.0.1:8085/admin/ for Django Admin. The Add Device link opens the Admin creation page.

## Admin and migrations

Create your own administrator interactively from the project root:

```bash
python manage.py createsuperuser
```

Enter your credentials directly in the terminal; do not share or commit them. Sign into Admin to add, change, delete, search, or filter devices. Django manages the session and permissions.

The `Device` model is in the `devices` app. Create migrations with `python manage.py makemigrations`, apply them with `python manage.py migrate`, and inspect them with `python manage.py showmigrations devices`. Run `python manage.py makemigrations --check --dry-run` to check for missing migrations.

## Seed and tests

```bash
python manage.py seed_devices
python manage.py seed_devices
python manage.py check
python manage.py test
```

The first seed adds 15 demo devices to an empty database: 11 online, 4 offline, and 5 locations, with 5 routers, 5 switches, and 5 servers. The second run adds none. Existing device IDs are skipped without changing their fields; totals differ when other records exist. Tests use an isolated test database and do not modify `db.sqlite3`.

## Django ORM and MTV

The Django project holds configuration and routes; the `devices` app owns the model, Admin, views, templates, and management command. A request follows: browser -> URL -> view -> model/ORM -> SQLite -> template -> browser. The ORM turns Python queryset operations into SQL, such as `filter()` into a `WHERE` condition and `count()` into `COUNT`.

Run `python manage.py shell` and try:

```python
from devices.models import Device
Device.objects.all()
Device.objects.count()
Device.objects.filter(status='Online')
Device.objects.filter(device_type='Router')
Device.objects.filter(location='Chennai')
Device.objects.filter(device_name__icontains='Cisco')
```

## Evidence checklist

Capture the Admin device list and CRUD controls after signing in, the dashboard totals, inventory search and type/status filters, both seed outputs, and the passing test summary. Do not include passwords or `.env` contents in screenshots.