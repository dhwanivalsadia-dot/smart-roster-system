import sqlite3

DB_NAME = "roster.db"

def get_connection():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS pods (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        lead_name TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS employees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        pod_id INTEGER NOT NULL,
        role TEXT NOT NULL,
        preferred_off_day INTEGER NOT NULL DEFAULT 6, -- 0=Mon, 6=Sun
        is_pod_lead INTEGER NOT NULL DEFAULT 0,
        active INTEGER NOT NULL DEFAULT 1,
        FOREIGN KEY (pod_id) REFERENCES pods(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS brands (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        pod_id INTEGER NOT NULL,
        FOREIGN KEY (pod_id) REFERENCES pods(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS brand_processes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        brand_id INTEGER NOT NULL,
        process_name TEXT NOT NULL, -- CS, ACC, Retention, NDR
        operating_rule TEXT NOT NULL, -- 365_DAYS, NO_HOLIDAYS, NO_SUNDAYS_HOLIDAYS
        min_coverage INTEGER NOT NULL DEFAULT 1,
        FOREIGN KEY (brand_id) REFERENCES brands(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS allocations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER NOT NULL,
        brand_process_id INTEGER NOT NULL,
        is_primary INTEGER NOT NULL DEFAULT 1,
        UNIQUE(employee_id, brand_process_id),
        FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE,
        FOREIGN KEY (brand_process_id) REFERENCES brand_processes(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS public_holidays (
        holiday_date TEXT PRIMARY KEY, -- YYYY-MM-DD
        name TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS availability_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER NOT NULL,
        event_date TEXT NOT NULL, -- YYYY-MM-DD
        event_type TEXT NOT NULL, -- PLANNED_LEAVE, COMP_OFF, SICK_LEAVE
        status TEXT NOT NULL DEFAULT 'APPROVED',
        notes TEXT,
        UNIQUE(employee_id, event_date),
        FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS roster_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        roster_date TEXT NOT NULL, -- YYYY-MM-DD
        employee_id INTEGER NOT NULL,
        status TEXT NOT NULL, -- WORKING, WEEKLY_OFF, PUBLIC_HOLIDAY, LEAVE, COMP_OFF
        notes TEXT,
        UNIQUE(roster_date, employee_id),
        FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
    );
    """)

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")