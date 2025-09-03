# SearchSmartly PoI Importer (Django)

A minimal Django project that imports Points of Interest (PoIs) from CSV, JSON, and XML files via a management command and exposes them in the Django Admin with search and filtering.

## Requirements

- Python 3.10+
- pip

## Quickstart

1) Create and activate a virtual environment (Windows PowerShell):

```powershell
python -m venv .venv
. .venv\Scripts\Activate.ps1
```

2) Install dependencies:

```powershell
pip install -r requirements.txt
```

3) Create the database and a superuser:

```powershell
python manage.py migrate
python manage.py createsuperuser
```

4) Import sample data:

```powershell
python manage.py import_pois data/sample.csv data/sample.json data/sample.xml
```

5) Run the server and open the admin:

```powershell
python manage.py runserver
```

Visit http://127.0.0.1:8000/admin/ and log in with your superuser.

## Management command: import_pois

The command accepts one or more file paths. It detects the file type by extension and imports records. Existing PoIs with the same `(external_id, source)` are updated; otherwise, new rows are created.

Supported formats:
- CSV columns: `poi_id, poi_name, poi_latitude, poi_longitude, poi_category, poi_ratings`
- JSON keys: `id, name, coordinates[latitude, longitude], category, ratings, description`
- XML tags: `pid, pname, platitude, plongitude, pcategory, pratings`

Ratings can be a list (JSON) or a delimited string (CSV/XML). The importer computes `average_rating` as the arithmetic mean if ratings exist.

## Admin features

- List columns: internal ID (pk), name, external ID, category, average rating
- Search: by internal ID (pk) and external ID
- Filter: by category

## Project layout

- `searchsmartly/` Django project
- `pois/` App with model, admin, and importer command
- `data/` Sample files

## Assumptions & Improvements

- Assumes UTF-8 files; robust encoding detection could be added.
- CSV/XML ratings are delimited by commas, semicolons, or whitespace; we split on non-digit/decimal separators.
- Coordinates in JSON can be an object with `latitude`/`longitude` or an array `[lat, lon]`.
- For large imports, batching and async/background processing could be added.
- Add DRF read-only API endpoints if needed in future.


