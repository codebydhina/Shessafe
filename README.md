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
```bash
pip install -r requirements.txt
```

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
```bash
python app.py
```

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
