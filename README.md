# SafeHer - Women Safety Analytics

SafeHer is a complete Flask website with a server-rendered frontend, backend APIs,
authentication, incident reporting, analytics, maps, safe-route guidance, and a
SQLite database for local development.

## Run locally

1. Create a virtual environment:

   ```powershell
   python -m venv venv
   venv\Scripts\Activate.ps1
   ```

2. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

3. Start the application:

   ```powershell
   python app.py
   ```

4. Open:

   ```text
   http://127.0.0.1:5000
   ```

The active local configuration is in `.env`. It uses `safeher.db`, creates the
tables automatically, and seeds sample incidents when the database is empty.

## Default admin account

The local `.env` creates this account automatically:

```text
Username: admin
Password: Admin@SafeHer2026
```

Change these values in `.env` before using the app beyond local development.

## Project structure

```text
app.py                 Flask application and routes
db.py                  SQLite/MySQL database abstraction
services/ai_service.py AI assistant and analytics
services/routing_service.py Geocoding and route safety scoring
templates/             Server-rendered frontend pages
static/css/style.css   Frontend styling
static/js/script.js    Shared frontend behavior
database/setup.sql     MySQL schema and sample data
tests/test_app.py      End-to-end Flask tests
safeher.db             Active local SQLite database
```

## Database modes

The application supports SQLite and MySQL.

For SQLite (default):

```text
DB_TYPE=sqlite
SQLITE_PATH=safeher.db
```

For MySQL:

```text
DB_TYPE=mysql
MYSQL_HOST=localhost
MYSQL_USER=root
MYSQL_PASSWORD=
MYSQL_DB=safeher
```

Run `database/setup.sql` before switching to MySQL.

## Main pages

| Page | Purpose |
|---|---|
| `/` | Platform overview and live report count |
| `/report` | Submit incident reports with optional GPS and evidence |
| `/dashboard` | Safety analytics and recent reports |
| `/heatmap` | Filterable incident map |
| `/routes` | Compare alternative routes by incident proximity |
| `/assistant` | Safety chat with offline fallback |
| `/sos` | Trusted contacts and SOS alert history |
| `/admin` | Admin report verification |

## Validation

Run the integration suite:

```powershell
python -m pytest -q
```
