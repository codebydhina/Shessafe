"""
db.py - Database abstraction layer for SheSafe.
Supports MySQL (via PyMySQL) and SQLite (automatic fallback for local dev/testing).
"""

import os
import sqlite3
from werkzeug.security import generate_password_hash


def get_db_type():
    """Return configured database type ('mysql' or 'sqlite')."""
    return os.getenv('DB_TYPE', 'sqlite').lower().strip()


def get_connection():
    """Create and return a database connection based on environment config."""
    db_type = get_db_type()
    if db_type == 'mysql':
        import pymysql
        import pymysql.cursors
        return pymysql.connect(
            host=os.getenv('MYSQL_HOST', 'localhost'),
            user=os.getenv('MYSQL_USER', 'root'),
            password=os.getenv('MYSQL_PASSWORD', ''),
            database=os.getenv('MYSQL_DB', 'safeher'),
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=False
        )
    else:
        db_path = os.getenv('SQLITE_PATH', 'safeher.db')
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys = ON;')
        return conn


def _adapt_query(query, db_type):
    """Adapt %s placeholders to ? when running on SQLite."""
    if db_type == 'sqlite':
        return query.replace('%s', '?')
    return query


def execute_query(query, params=(), fetchone=False, fetchall=False, commit=False):
    """
    Execute a parameterized SQL query safely across MySQL and SQLite.
    Returns dict / list of dicts for SELECT, or lastrowid for INSERT when commit=True.
    """
    db_type = get_db_type()
    adapted = _adapt_query(query, db_type)
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(adapted, params)
        result = None
        if fetchone:
            row = cursor.fetchone()
            result = dict(row) if row is not None else None
        elif fetchall:
            rows = cursor.fetchall()
            result = [dict(r) for r in rows]
        if commit:
            conn.commit()
            if not fetchone and not fetchall:
                result = cursor.lastrowid
        cursor.close()
        return result
    finally:
        conn.close()


def init_db():
    """Initialize SQLite schema & seed data if needed, and ensure default admin user exists."""
    db_type = get_db_type()
    if db_type == 'sqlite':
        conn = get_connection()
        try:
            cur = conn.cursor()
            cur.executescript("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS incidents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NULL,
                    name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    location TEXT NOT NULL,
                    latitude REAL NULL,
                    longitude REAL NULL,
                    incident_type TEXT NOT NULL,
                    severity TEXT NOT NULL DEFAULT 'Medium',
                    incident_date TEXT NOT NULL,
                    incident_time TEXT NULL,
                    description TEXT,
                    is_anonymous INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'Pending',
                    evidence_filename TEXT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS emergency_contacts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    contact_name TEXT NOT NULL,
                    relationship TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    email TEXT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS sos_alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NULL,
                    latitude REAL NULL,
                    longitude REAL NULL,
                    status TEXT NOT NULL DEFAULT 'Pending',
                    contacts_notified INTEGER NOT NULL DEFAULT 0,
                    notes TEXT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
                );
            """)

            # Seed sample incidents if table is empty
            count = cur.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
            if count == 0:
                samples = [
                    ('Priya Sharma', '9876543210', 'MG Road, Bengaluru', 12.9756, 77.6066, 'Harassment', 'High', '2025-06-10', '20:30:00', 'Faced verbal harassment near the bus stop in the evening.', 0, 'Verified'),
                    ('Anonymous', '9876543211', 'Andheri Station, Mumbai', 19.1197, 72.8464, 'Stalking', 'High', '2025-06-15', '21:15:00', 'Was followed by an unknown person from the station to the main road.', 1, 'Verified'),
                    ('Kavya Reddy', '9876543212', 'Connaught Place, Delhi', 28.6315, 77.2167, 'Eve Teasing', 'Medium', '2025-06-18', '19:45:00', 'A group of men passed inappropriate comments while walking.', 0, 'Verified'),
                    ('Anonymous', '9876543213', 'Koramangala, Bengaluru', 12.9352, 77.6245, 'Unsafe Area', 'Medium', '2025-06-20', '22:00:00', 'Street has no lighting at night, feels unsafe to walk alone.', 1, 'Pending'),
                    ('Meera Iyer', '9876543214', 'Sector 18, Noida', 28.5708, 77.3261, 'Theft', 'High', '2025-06-22', '18:20:00', 'Bag was snatched near the metro station entrance.', 0, 'Verified'),
                    ('Ananya Nair', '9876543215', 'Indiranagar 100ft Road, Bengaluru', 12.9784, 77.6408, 'Harassment', 'Medium', '2025-07-02', '20:10:00', 'Persistent catcalling near poorly lit side lane.', 0, 'Verified'),
                    ('Anonymous', '9876543216', 'Bandra West, Mumbai', 19.0596, 72.8295, 'Unsafe Area', 'Low', '2025-07-05', '23:00:00', 'Broken streetlights along the pedestrian walkway.', 1, 'Pending'),
                    ('Riya Kapoor', '9876543217', 'Hauz Khas, Delhi', 28.5494, 77.2001, 'Stalking', 'High', '2025-07-09', '21:40:00', 'Followed by a vehicle for two blocks.', 1, 'Verified'),
                ]
                cur.executemany("""
                    INSERT INTO incidents (name, phone, location, latitude, longitude, incident_type, severity, incident_date, incident_time, description, is_anonymous, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, samples)
            conn.commit()
        finally:
            conn.close()

    # Ensure default admin account exists (works for both MySQL and SQLite)
    admin_username = os.getenv('ADMIN_USERNAME', 'admin')
    admin_password = os.getenv('ADMIN_PASSWORD', 'Admin@SafeHer2026')
    try:
        existing_admin = execute_query(
            "SELECT id FROM users WHERE username = %s",
            (admin_username,),
            fetchone=True
        )
        if not existing_admin:
            execute_query(
                "INSERT INTO users (username, email, password_hash, role) VALUES (%s, %s, %s, %s)",
                (admin_username, f"{admin_username}@shesafe.local", generate_password_hash(admin_password), 'admin'),
                commit=True
            )
    except Exception:
        # In case MySQL tables aren't created yet before setup.sql is run
        pass
