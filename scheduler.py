import calendar
from datetime import date
from database import get_connection

def is_process_active(operating_rule: str, day_obj: date, is_holiday: bool) -> bool:
    is_sunday = day_obj.weekday() == 6
    if operating_rule == "365_DAYS":
        return True
    if operating_rule == "NO_HOLIDAYS":
        return not is_holiday
    if operating_rule == "NO_SUNDAYS_HOLIDAYS":
        return (not is_holiday) and (not is_sunday)
    return True

def generate_monthly_roster(year: int, month: int) -> int:
    conn = get_connection()
    cur = conn.cursor()

    _, num_days = calendar.monthrange(year, month)
    start_str = f"{year}-{month:02d}-01"
    end_str = f"{year}-{month:02d}-{num_days:02d}"

    # Load holidays
    cur.execute("SELECT holiday_date FROM public_holidays WHERE holiday_date BETWEEN ? AND ?", (start_str, end_str))
    holidays = {row["holiday_date"] for row in cur.fetchall()}

    # Load approved leaves / comp-offs
    cur.execute("""
        SELECT employee_id, event_date, event_type, notes
        FROM availability_events
        WHERE event_date BETWEEN ? AND ? AND status = 'APPROVED'
    """, (start_str, end_str))
    avail_map = {(r["employee_id"], r["event_date"]): (r["event_type"], r["notes"] or "") for r in cur.fetchall()}

    # Load active employees
    cur.execute("SELECT id, preferred_off_day, is_pod_lead FROM employees WHERE active = 1")
    employees = cur.fetchall()

    # Check which employees support 365_DAYS processes (they work on public holidays unless on leave)
    cur.execute("""
        SELECT DISTINCT a.employee_id
        FROM allocations a
        JOIN brand_processes bp ON a.brand_process_id = bp.id
        WHERE bp.operating_rule = '365_DAYS'
    """)
    emp_365 = {r["employee_id"] for r in cur.fetchall()}

    entries = []
    for day in range(1, num_days + 1):
        d_obj = date(year, month, day)
        d_str = d_obj.isoformat()
        is_hol = d_str in holidays
        weekday = d_obj.weekday()

        for emp in employees:
            eid = emp["id"]
            if (eid, d_str) in avail_map:
                ev_type, ev_notes = avail_map[(eid, d_str)]
                status = "COMP_OFF" if ev_type == "COMP_OFF" else "LEAVE"
                notes = ev_notes or ev_type
            elif is_hol and eid not in emp_365:
                status = "PUBLIC_HOLIDAY"
                notes = "Public Holiday"
            elif weekday == emp["preferred_off_day"]:
                status = "WEEKLY_OFF"
                notes = "Weekly Off"
            else:
                status = "WORKING"
                notes = ""

            entries.append((d_str, eid, status, notes))

    cur.executemany("""
        INSERT INTO roster_entries (roster_date, employee_id, status, notes)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(roster_date, employee_id) DO UPDATE SET
            status = excluded.status,
            notes = excluded.notes
    """, entries)

    conn.commit()
    conn.close()
    return len(entries)

def detect_conflicts(year: int, month: int) -> list[dict]:
    conn = get_connection()
    cur = conn.cursor()

    _, num_days = calendar.monthrange(year, month)
    start_str = f"{year}-{month:02d}-01"
    end_str = f"{year}-{month:02d}-{num_days:02d}"

    cur.execute("SELECT holiday_date FROM public_holidays WHERE holiday_date BETWEEN ? AND ?", (start_str, end_str))
    holidays = {row["holiday_date"] for row in cur.fetchall()}

    # Roster map: (date, emp_id) -> status
    cur.execute("""
        SELECT roster_date, employee_id, status
        FROM roster_entries
        WHERE roster_date BETWEEN ? AND ?
    """, (start_str, end_str))
    roster_map = {(r["roster_date"], r["employee_id"]): r["status"] for r in cur.fetchall()}

    if not roster_map:
        conn.close()
        return []

    # Load all brand processes with pod info
    cur.execute("""
        SELECT bp.id AS bp_id, b.name AS brand_name, b.pod_id, p.name AS pod_name,
               bp.process_name, bp.operating_rule, bp.min_coverage
        FROM brand_processes bp
        JOIN brands b ON bp.brand_id = b.id
        JOIN pods p ON b.pod_id = p.id
    """)
    processes = cur.fetchall()

    # Allocations per brand_process
    cur.execute("""
        SELECT a.brand_process_id, e.id AS emp_id, e.name AS emp_name
        FROM allocations a
        JOIN employees e ON a.employee_id = e.id
        WHERE e.active = 1
    """)
    bp_allocs = {}
    emp_load = {}
    for r in cur.fetchall():
        bp_allocs.setdefault(r["brand_process_id"], []).append((r["emp_id"], r["emp_name"]))
        emp_load[r["emp_id"]] = emp_load.get(r["emp_id"], 0) + 1

    # Active employees per pod for backup recommendations
    cur.execute("SELECT id, name, pod_id, is_pod_lead FROM employees WHERE active = 1")
    pod_emps = {}
    for r in cur.fetchall():
        pod_emps.setdefault(r["pod_id"], []).append(dict(r))

    conflicts = []
    for day in range(1, num_days + 1):
        d_obj = date(year, month, day)
        d_str = d_obj.isoformat()
        is_hol = d_str in holidays

        for proc in processes:
            if not is_process_active(proc["operating_rule"], d_obj, is_hol):
                continue

            assigned = bp_allocs.get(proc["bp_id"], [])
            working = []
            off_list = []
            assigned_ids = set()

            for eid, ename in assigned:
                assigned_ids.add(eid)
                st = roster_map.get((d_str, eid), "WORKING")
                if st == "WORKING":
                    working.append(ename)
                else:
                    off_list.append(f"{ename} ({st})")

            if len(working) < proc["min_coverage"]:
                severity = "HARD (Zero Coverage)" if len(working) == 0 else "SOFT (Understaffed)"

                # Recommend same-pod WORKING employees not already assigned to this process
                candidates = []
                for cand in pod_emps.get(proc["pod_id"], []):
                    cid = cand["id"]
                    if cid not in assigned_ids and roster_map.get((d_str, cid)) == "WORKING":
                        load = emp_load.get(cid, 0)
                        tag = " [Lead]" if cand["is_pod_lead"] else ""
                        candidates.append((load, cand["is_pod_lead"], f"{cand['name']}{tag}"))

                candidates.sort(key=lambda x: (x[1], x[0]))  # Prefer specialists with lowest load first
                backups = ", ".join([c[2] for c in candidates[:2]]) if candidates else "No same-pod backup free"

                conflicts.append({
                    "Date": d_str,
                    "Day": d_obj.strftime("%a"),
                    "Pod": proc["pod_name"],
                    "Brand": proc["brand_name"],
                    "Process": proc["process_name"],
                    "Rule": proc["operating_rule"],
                    "Required": proc["min_coverage"],
                    "Working": len(working),
                    "Severity": severity,
                    "Absent / Off": ", ".join(off_list) if off_list else "Unassigned",
                    "Recommended Backup": backups
                })

    conn.close()
    return conflicts

def update_roster_entry(roster_date: str, employee_id: int, new_status: str, notes: str = "Manual Override"):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO roster_entries (roster_date, employee_id, status, notes)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(roster_date, employee_id) DO UPDATE SET
            status = excluded.status,
            notes = excluded.notes
    """, (roster_date, employee_id, new_status, notes))
    conn.commit()
    conn.close()