# CRMS: Crime Report Management System

Flask + MySQL backend, single-file Tailwind/Chart.js frontend with a cyber-funk dark UI.

## Structure
```
crms/
├── app.py            # Flask API, auth, role checks, auto-seed
├── schema.sql        # MySQL schema (auto-applied on first run)
├── static/index.html # Whole frontend (landing, auth, dashboards, charts)
└── uploads/          # Evidence files (created automatically)
```

## Run
1. Start MySQL (XAMPP's MySQL works: start it from the XAMPP control panel).
2. Install dependencies (Python 3.9+):
   ```
   pip install flask pymysql cryptography
   ```
3. Optional DB settings (defaults: host `127.0.0.1`, user `root`, empty password):
   ```
   # Windows PowerShell
   $env:DB_PASS="yourpassword"
   # macOS / Linux
   export DB_PASS=yourpassword
   ```
4. Start the app. It creates the `crms` database, tables and demo data on first run:
   ```
   python app.py
   ```
5. Open http://localhost:5000

## Demo logins (also on the login page as Quick Login)
| Role    | Email             | Password     |
|---------|-------------------|--------------|
| Citizen | citizen@crms.in   | Citizen@123  |
| Officer | officer@crms.in   | Officer@123  |
| Admin   | admin@crms.in     | Admin@123    |

To reset demo data: `DROP DATABASE crms;` and run `python app.py` again.

## Roles
- **Citizen**: file complaints (3-step form with evidence upload), see own cases, track by ID.
- **Officer**: dashboard, searchable records, verify, add notes, change status, mark urgent.
- **Admin**: everything above plus assign officers, edit or delete records, create officer accounts (badge, station, rank), manage users, view activity logs.
- **Public**: landing page and tracking by complaint ID, no login.

## Notes
- Set `SECRET` to a long random string before any real deployment.
- Uploaded evidence is served from `/uploads/`; add access control before production use.
- PHP/XAMPP: the MySQL schema is reusable as is, but the API in `app.py` is Flask only.
