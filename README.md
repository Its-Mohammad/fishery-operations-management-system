# Fishery Operations Management System

A Django-based operations platform for managing the full lifecycle of fishery farm contracts. The system starts with farm registration and contract approval, then tracks inspection, laboratory testing, harvest, settlement, processing, contract inventory, Excel imports/exports, transportation costs, reporting, and operational notifications.

The project is designed for internal fishery operations teams, including contracts, quality control, laboratory, harvest, processing, transportation, and management users.

## Core Features

- Register fish farms, owners, location data, fish type, estimated tonnage, pricing, and contract details
- Contract approval workflow for contract managers and fishery managers
- Inspector assignment, inspection result entry, report upload, and technical approval or rejection
- Sample dispatch tracking with test code, sample count, destination laboratories, and notes
- Laboratory result management for microbial and antibiotic residue tests
- Harvest inspector assignment, harvest log entry, harvest locking, and harvest completion
- Settlement sheet upload and signed settlement file tracking
- Processing record management through manual forms or Excel import
- Processing site inventory and contract inventory by product size/category
- Contract export Excel import with inventory shortage detection
- Transportation tracking for factory transfer, ice supply, driver cost, labor cost, and destination
- Dashboard, printable reports, summary reports, and Excel exports
- Activity audit log for important farm workflow events
- Internal notifications with WebSocket delivery
- Read-only API for farms, farm statistics, and harvest logs

## User Roles

The system includes role-based behavior for the following users:

- `fishery_staff`: creates and tracks initial farm records
- `fishery_manager`: performs management approvals and monitors workflow progress
- `deputy_manager`: provides higher-level management access
- `qc_manager`: assigns inspectors and manages quality-control steps
- `inspector`: records inspections and sample dispatch information
- `contract_manager`: handles initial contract approval, contract upload, and settlement files
- `lab_controller`: records laboratory results
- `processing_staff`: manages processing records, exports, and inventory
- `transport_staff`: records transportation and related costs
- `admin`: has full system access

## Operational Workflow

1. A user registers a farm and the system generates a farm reference number.
2. The contract manager reviews the initial information and pricing, then approves or rejects it.
3. The fishery manager performs the management approval step.
4. The quality-control manager assigns an inspector to the farm.
5. The inspector submits inspection findings and, when approved, dispatches samples to the laboratory.
6. The laboratory controller records the required lab results. When lab checks pass, the farm moves to harvest.
7. Harvest inspectors are assigned and harvest logs are recorded.
8. After harvest completion, settlement and signed settlement files are uploaded.
9. Processing records are entered manually or imported from Excel, creating product category inventory.
10. Contract export Excel files are imported and checked against available inventory.
11. After processing and final checks are complete, the farm contract can be marked as completed.

## Main Domain Models

- `Farm`: the main farm and contract record
- `Inspection`: inspector assignment and inspection result
- `LabResult`: laboratory result files and metadata
- `HarvestLog`: harvest quantities, dates, boxes, driver data, and attachments
- `Processing`: processing batches, product categories, weights, boxes, losses, and source Excel data
- `ProcessingExport`: exported product quantities by processing site
- `ContractExportBatch` and `ContractExportLine`: imported contract export files and inventory checks
- `ContractInventoryOpening`: opening inventory imported from the `All Remains` Excel sheet
- `Transportation`: transportation, ice, labor, and cost records
- `ActivityLog`: audit trail for workflow actions and field changes
- `Notification`: internal user notifications

## Excel Support

The project uses `openpyxl` for importing and exporting Excel files.

Supported Excel flows:

- Import processing sheets and extract metadata, raw weights, product categories, box counts, and loss metrics
- Import contract export sheets with contracts in row 1, categories in row 2, weights in rows 3 and 4, and boxes in row 5
- Import opening contract inventory from a sheet named `All Remains`
- Export farm reports and summary reports for management review

## API

The API is implemented with Django REST Framework and uses session authentication by default.

Main endpoints:

- `GET /api/farms/`: list farms with `status` and `fish_type` filters
- `GET /api/farms/<id>/`: retrieve full farm details
- `GET /api/farms/stats/`: retrieve aggregate farm statistics
- `GET /api/harvest-logs/`: list harvest log records

## Technology Stack

- Python
- Django 4.2
- Django REST Framework
- Django Channels and Daphne for WebSocket support
- django-filter
- django-import-export
- django-axes for login attempt protection
- django-cleanup for uploaded file cleanup
- openpyxl for Excel processing
- Bootstrap, Bootstrap Icons, Leaflet, Chart.js, and Driver.js on the frontend

## Local Setup

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

After starting the development server:

- Main dashboard: `http://127.0.0.1:8000/dashboard/`
- Django admin: `http://127.0.0.1:8000/admin/`

To run the ASGI app with WebSocket support:

```bash
daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

## Environment Variables

An example production environment file is available at `deployment.env.example`.

Important variables:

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

In production, always set a real `DJANGO_SECRET_KEY` and keep `DJANGO_DEBUG=False`.

## Project Structure

```text
apps/
  accounts/       Users, roles, profile, theme, and sidebar preferences
  api/            Read-only API endpoints
  core/           Shared middleware, validators, mixins, and helpers
  farms/          Main fishery workflow models, forms, views, and Excel tools
  notifications/  Internal notifications and WebSocket consumer
  reports/        Reports and Excel exports
config/           Django settings, URL routing, ASGI, and WSGI
static/           Project CSS/JS and vendor assets
templates/        HTML templates
media/            Runtime uploads, intentionally not committed
logs/             Runtime logs, intentionally not committed
```

## Files Intentionally Excluded From Git

The repository intentionally excludes runtime and local-only data:

- Local SQLite database: `db.sqlite3`
- Uploaded files in `media/`
- Runtime logs in `logs/`
- Python cache files such as `__pycache__`
- Package archives, wheels, and offline package folders
- `.env` files and local secrets

## Health Checks and Tests

Quick project check:

```bash
python manage.py check
python manage.py test
```

Production-oriented checks:

```bash
python manage.py check --deploy
```

## Deployment

Basic production command sequence:

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py check --deploy
daphne -b 0.0.0.0 -p 8000 config.asgi:application
```

In production, serve `staticfiles/` and `media/` through a web server or reverse proxy.

See `DEPLOYMENT.md` for more deployment details.

## Operational Notes

- Back up the database before importing or resetting inventory data.
- Excel input files must follow the expected structure for their import type.
- Create the first admin account with `createsuperuser`.
- Real contract data, lab files, settlement files, and uploads must not be committed to Git.
