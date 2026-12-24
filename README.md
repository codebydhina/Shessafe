<<<<<<< HEAD
# SafeHer — Women Safety Analytics

A simple, beginner-friendly Flask web app for reporting women's safety incidents
and viewing basic analytics. Built as a college mini project.

---

## 🧰 Tech Stack
- **Frontend:** HTML5, CSS3, JavaScript
- **Backend:** Python Flask
- **Database:** MySQL
- **Charts:** Chart.js

---

## 📁 Project Structure
```
SafeHer/
├── app.py                  # Main Flask application
├── requirements.txt        # Python dependencies
├── database/
│   └── setup.sql            # MySQL database + table creation script
├── static/
│   ├── css/style.css        # All styling (glassmorphism, dark theme)
│   ├── js/script.js         # Navbar toggle, validation, flash auto-hide
│   └── images/               # (empty, for any future images)
└── templates/
    ├── base.html             # Shared layout (navbar + footer)
    ├── home.html              # Home page
    ├── report.html            # Report Incident form
    └── dashboard.html         # Analytics dashboard
```

---

## ▶️ How to Run in VS Code

### 1. Open the folder
Open the `SafeHer` folder in VS Code (`File → Open Folder`).

### 2. Create a virtual environment (recommended)
Open the VS Code terminal (`` Ctrl + ` ``) and run:
```bash
python -m venv venv
```
Activate it:
- **Windows:** `venv\Scripts\activate`
- **Mac/Linux:** `source venv/bin/activate`

### 3. Install dependencies
=======
# ShesSafe — Women Safety Analytics App

A mini project with:
- **Frontend:** one single file, `index.html` (HTML + CSS + JavaScript). Uses Leaflet for the map and Chart.js for the analytics charts (loaded from CDN, so you need an internet connection in the browser).
- **Backend:** `app.py`, a small Flask API. No database — all data lives in memory while the server runs, which resets each time you restart it.

## Features
1. **Login / Register** — create an account or log in before accessing the app
2. **Safety Map** — zones colored by a live safety score (0–100)
3. **Report an Incident** — submitting a report updates the affected zone's score
4. **Analytics Dashboard** — totals, safest/riskiest zone, incident-type chart, 7-day trend
5. **Live Location (simulated)** — toggle "sharing" to watch a marker move along a demo path

### About the login system
- Accounts are stored **in memory** on the backend (a Python dict) — simple on purpose for a mini project. They reset whenever you restart `app.py`.
- Passwords are hashed with Werkzeug's `generate_password_hash` / `check_password_hash` (never stored in plain text).
- There's no session/token system — once logged in, the browser just remembers your name via `localStorage` until you click the logout (⏻) button. This is fine for a demo but not meant for production use.

## How to run this in VS Code

### 1. Open the folder
Open the `shesafe` folder in VS Code (`File → Open Folder…`).

### 2. Install Python dependencies
Open a terminal in VS Code (`` Ctrl+` `` / `` Cmd+` ``) and run:

>>>>>>> bfeb17e56cfcaa3573bf67a05bb01cd70e379903
```bash
pip install -r requirements.txt
```

<<<<<<< HEAD
### 4. Set up the MySQL database
Make sure MySQL is installed and running. Then run the setup script:
```bash
mysql -u root -p < database/setup.sql
```
(Enter your MySQL password when prompted.)

This creates the `safeher` database with the `incidents` table and a few sample rows.

### 5. Update database credentials
Open `app.py` and update these lines if your MySQL username/password are different:
```python
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''   # <-- put your MySQL password here
```

### 6. Run the app
In the VS Code terminal:
=======
> If you have multiple Python versions, you may need `pip3` instead of `pip`.

### 3. Start the backend
In the same terminal:

>>>>>>> bfeb17e56cfcaa3573bf67a05bb01cd70e379903
```bash
python app.py
```

<<<<<<< HEAD
### 7. Open in browser
Go to: **http://127.0.0.1:5000**

---

## 📄 Pages
| Page | Route | Description |
|------|-------|-------------|
| Home | `/` | Project intro, features, call-to-action |
| Report Incident | `/report` | Form to submit a new incident report |
| Analytics Dashboard | `/dashboard` | Total reports, bar chart, recent reports table |

---

## 🗄️ Database Table: `incidents`
| Column | Type |
|--------|------|
| id | INT (auto increment) |
| name | VARCHAR(100) |
| phone | VARCHAR(15) |
| location | VARCHAR(150) |
| incident_type | VARCHAR(50) |
| incident_date | DATE |
| description | TEXT |
| created_at | TIMESTAMP |

---

## ✅ Notes
- All form fields are validated both in the browser and on the server.
- Flash messages confirm successful submissions or show validation errors.
- The dashboard chart and table update automatically as new reports are added.
=======
You should see:
```
ShesSafe backend running on http://127.0.0.1:5000
```

Leave this terminal running — it needs to stay open while you use the app.

### 4. Open the frontend
Right-click `index.html` in VS Code's file explorer and choose **"Open with Live Server"** (if you have the Live Server extension), or simply double-click `index.html` in your file explorer to open it directly in your browser.

Either way works — the page calls the backend at `http://127.0.0.1:5000`, which is already running from step 3.

## Project structure
```
shesafe/
├── index.html        # entire frontend (HTML + CSS + JS)
├── app.py             # Flask backend / API
├── requirements.txt   # Python dependencies
└── README.md
```

## API endpoints (for reference)
| Method | Endpoint                 | Purpose                              |
|--------|---------------------------|---------------------------------------|
| POST   | `/api/register`            | Create a new account                 |
| POST   | `/api/login`               | Log in with username + password      |
| GET    | `/api/zones`               | List zones with safety scores        |
| GET    | `/api/incidents`           | List incident reports                |
| POST   | `/api/incidents`           | Submit a new incident report         |
| GET    | `/api/analytics`           | Aggregated stats + trend data        |
| GET    | `/api/location/simulate`   | Next point on the demo location path |
| POST   | `/api/location/reset`      | Reset the simulated path to start    |

## Notes for your project write-up
- No database is used — data is stored in Python lists in memory (resets on restart). This keeps the mini project simple; swapping in SQLite later would only require changing the functions in `app.py`.
- The map uses OpenStreetMap tiles via Leaflet (free, no API key needed).
- "Live location" is simulated with a fixed path for demo purposes — a real version would use the browser's Geolocation API.
>>>>>>> bfeb17e56cfcaa3573bf67a05bb01cd70e379903
