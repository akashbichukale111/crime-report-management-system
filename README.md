# CRMS — Crime Report Management System

**Live Demo:** https://crms-psi-five.vercel.app  
**GitHub Repository:** https://github.com/akashbichukale111/crime-report-management-system

> Full-stack **Crime Report Management System (CRMS)** built with **Python (Flask)**, **MySQL** (with automatic SQLite fallback on Vercel), **Tailwind CSS**, **Lucide Icons**, **Chart.js**, and **jsPDF** — featuring a cyber-dark glassmorphic UI, role-based access control (**Citizen**, **Police Officer**, **Admin**), live complaint tracking, evidence uploads, printable official receipts, CSV/PDF analytics, and an interactive **CRMS Assistant** chatbot.

---

## Demo Logins (1-Click Quick Login on `/#/login`)

| Role | Email | Password |
|---|---|---|
| **Citizen** | `citizen@crms.in` | `Citizen@123` |
| **Officer** | `officer@crms.in` | `Officer@123` |
| **Admin** | `admin@crms.in` | `Admin@123` |

---

## 1. Project Overview

### Problem Statement
In traditional crime reporting systems, complaints and records are often maintained manually, making it difficult to retrieve information, track complaint status, and manage large volumes of data. Manual processes lead to delays, duplication of records, and communication gaps between citizens and police officers.

### Objectives
- Provide an online platform for citizens to register crime complaints anytime.
- Maintain crime records in a centralized relational database.
- Allow citizens and the public to track complaint progress in real time using a unique Complaint ID (`CRMS-YYYY-XXXX`).
- Enable police officers to review complaints, inspect evidence, and log investigation updates.
- Reduce paperwork and manual errors while enforcing role-based access control.
- Generate visual analytics and one-click CSV / PDF summary reports.

---

## 2. System Architecture & Diagrams

### System Architecture
```mermaid
flowchart LR
    U["Public / Citizen / Officer / Admin"] -->|"HTTPS / SPA"| FE["Frontend (Tailwind CSS + Vanilla JS + Chart.js + jsPDF)"]
    FE -->|"REST API + Bearer Token"| API["Flask Backend (app.py)"]
    API -->|"Local / Production MySQL"| MYSQL[("MySQL Database (crms)")]
    API -->|"Serverless Fallback (Vercel)"| SQLITE[("SQLite (/tmp/crms.db)")]
    API -->|"Evidence Files"| UP["uploads/"]
```

### Complaint Lifecycle Flow
```mermaid
flowchart LR
    S["1. Submitted"] --> V["2. Verified"]
    V --> I["3. Under Investigation"]
    I --> A["4. Action Taken"]
    A --> C["5. Closed"]
    V -->|"Insufficient Details"| R["Rejected"]
```

### Database ER Diagram
```mermaid
erDiagram
    USERS ||--o{ COMPLAINTS : "files (citizen_id)"
    USERS ||--o{ COMPLAINTS : "investigates (assigned_to)"
    COMPLAINTS ||--o{ UPDATES : "has timeline (complaint_id)"

    USERS {
        int id PK
        varchar name
        varchar email UK
        varchar pw
        enum role "citizen | officer | admin"
        varchar badge
        varchar station
        varchar rank_name
        tinyint active
        timestamp created_at
    }

    COMPLAINTS {
        int id PK
        varchar cid UK "CRMS-YYYY-XXXX"
        int citizen_id FK
        int assigned_to FK
        varchar crime_type
        datetime incident_at
        varchar location
        varchar city
        varchar police_station
        text description
        varchar evidence
        enum status
        enum priority "normal | urgent"
        datetime created_at
    }

    UPDATES {
        int id PK
        int complaint_id FK
        varchar status
        varchar note
        varchar by_name
        datetime created_at
    }

    LOGS {
        int id PK
        varchar actor
        varchar action
        datetime created_at
    }
```

---

## 3. Modules Implemented

1. **User Registration & Role-Based Login**
   - Citizen sign-up (`POST /api/signup`) with Werkzeug password hashing and 8+ character validation.
   - Token-authenticated login (`POST /api/login`) using `itsdangerous.URLSafeTimedSerializer`.
   - Role-based route & API protection (`citizen`, `officer`, `admin`) and active-account enforcement.
   - 1-click **Demo Quick Login** buttons on `#/login`.

2. **Crime Complaint Registration (Citizen)**
   - 3-step wizard: Crime Category (`Theft`, `Cybercrime`, `Assault`, `Fraud`, `Missing Person`, `Domestic Violence`, `Vandalism`, `Other`), Incident Date & Time, City, Location, optional Police Station, Description, optional Evidence upload (up to 8 MB), and Urgent flag.
   - Generates a unique Complaint ID (`CRMS-YYYY-XXXX`) and opens a printable **Official Complaint Receipt** modal.

3. **Complaint Tracking (Public & Citizen)**
   - Accessible from the landing page Quick Track bar or `#/track/<ID>` without login.
   - Displays a 5-step visual progress bar (`Submitted` → `Verified` → `Under Investigation` → `Action Taken` → `Closed`) and a timestamped officer remarks timeline.

4. **Police Officer Module**
   - View assigned or all complaints, filter by `Assigned to me`, status, category, location, or date range.
   - Open any case drawer to inspect citizen details and uploaded evidence, verify reports, update status, mark urgent, and post timestamped investigation notes.

5. **Admin Module**
   - Manage Citizen accounts (view, **Activate / Deactivate** toggle, or delete).
   - Create and manage Police Officer accounts (Name, Email, Badge ID, Police Station, Rank).
   - Assign complaints to officers, edit complaint details, delete records, and monitor system-wide KPIs and **Activity Logs**.

6. **Crime Record Management**
   - Centralized searchable table across Complaint ID, Citizen Name, Description, Category, Status, Location/City, and Date Range.

7. **Report Generation & Analytics + CRMS Assistant**
   - Interactive **Chart.js** visualizations: Complaints by Category (Bar), Case Status Distribution (Doughnut), and Monthly Incident Trend (Line).
   - One-click **Export CSV** and **Export PDF** (via `jsPDF` + `autoTable`).
   - Floating **CRMS Assistant** chatbot for instant help on filing, emergency helplines (`112`, `1091`, `1930`), and live Complaint ID lookups.

---

## 4. Tech Stack & Project Structure

- **Frontend:** HTML5, Tailwind CSS (CDN), Vanilla JavaScript, Lucide Icons, Chart.js, jsPDF
- **Backend:** Python 3.9+, Flask, Werkzeug, itsdangerous, PyMySQL, Cryptography
- **Database:** MySQL (local / XAMPP) & SQLite (`/tmp/crms.db` automatic fallback on Vercel serverless)

```text
crms/
├── app.py              # Flask REST API, auth, role guards, DB & auto-seeder
├── schema.sql          # MySQL schema with foreign keys
├── seed.py             # Standalone DB reset & Indian demo data seeder
├── requirements.txt    # Python dependencies (flask, pymysql, cryptography)
├── README.md           # Project documentation
├── crms-demo.html      # Standalone static demo snapshot
└── static/
    ├── index.html      # Single-page frontend (landing, auth, dashboards, chatbot)
    ├── bg.jpg          # Cyber background image
    └── sticker.webp    # Floating hero illustration
```

---

## 5. REST API Endpoints

| Method | Endpoint | Access | Description |
|---|---|---|---|
| `POST` | `/api/signup` | Public | Register a new citizen account |
| `POST` | `/api/login` | Public | Sign in and receive Bearer token |
| `GET` | `/api/public/stats` | Public | Landing page KPIs (total, closed, officers, cities) |
| `GET` | `/api/track/<cid>` | Public | Public complaint status & timeline by ID |
| `GET` | `/api/complaints` | Authenticated | List/search/filter complaints (scoped by role) |
| `POST` | `/api/complaints` | Authenticated | File a new complaint with optional evidence upload |
| `GET` | `/api/complaints/<cid>` | Authenticated | Get full complaint details & timeline |
| `PUT` | `/api/complaints/<cid>` | Officer, Admin | Update status, priority, notes, or assignment |
| `DELETE` | `/api/complaints/<cid>` | Admin | Delete a complaint record |
| `GET` | `/api/analytics` | Authenticated | Aggregated category, status, and monthly stats |
| `GET` | `/api/officers` | Officer, Admin | List all police officers |
| `GET` | `/api/users?role=...` | Admin | List citizens or officers |
| `POST` | `/api/users` | Admin | Create a new police officer account |
| `PATCH` | `/api/users/<uid>/toggle` | Admin | Activate or deactivate a user account |
| `DELETE` | `/api/users/<uid>` | Admin | Delete a user account (without complaints) |
| `GET` | `/api/logs` | Admin | Latest 200 system activity logs |

---

## 6. Local Setup & Run

1. **Start MySQL** (e.g., via XAMPP Control Panel or local MySQL service on `127.0.0.1:3306`).
2. **Install Python dependencies** (Python 3.9+):
   ```bash
   pip install -r requirements.txt
   ```
3. **Configure database credentials** (defaults: `DB_HOST=127.0.0.1`, `DB_USER=root`, `DB_PASS=""`):
   ```powershell
   # Windows PowerShell
   $env:DB_PASS="root"
   ```
   ```bash
   # macOS / Linux
   export DB_PASS=root
   ```
4. **(Optional) Reset & seed demo data:**
   ```bash
   python seed.py
   ```
5. **Start the server:**
   ```bash
   python app.py
   ```
6. Open **http://localhost:5000** in your browser.

### Vercel Deployment Notes
- On Vercel (`VERCEL` environment variable set), if `DB_HOST` is not configured, `app.py` automatically initializes and seeds `/tmp/crms.db` (SQLite) and stores uploads in `/tmp/uploads` so the live demo works out of the box.
- To connect a persistent cloud MySQL database on Vercel, set `DB_HOST`, `DB_USER`, `DB_PASS`, and `SECRET` in Vercel Project Environment Variables.
