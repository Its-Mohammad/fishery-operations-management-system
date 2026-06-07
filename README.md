# FMS v3

Django-based fishery management system.

## Local setup

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

For production settings, copy the variables from `deployment.env.example` into the server environment. See `DEPLOYMENT.md` for deployment notes.

## Repository notes

Runtime data is intentionally not committed:

- `db.sqlite3`
- `media/` uploads
- `logs/`
- package archives and wheel folders
- Python cache files
