import calendar
from datetime import date
import pandas as pd
import streamlit as st
from database import get_connection, init_db
from scheduler import generate_monthly_roster, detect_conflicts, update_roster_entry

st.set_page_config(page_title="Smart Roster System", page_icon="📅", layout="wide")
init_db()

# --- Sidebar Controls ---
st.sidebar.title("📅 Smart Roster System")
selected_year = st.sidebar.selectbox("Year", [2026, 2027], index=0)
selected_month = st.sidebar.selectbox(
    "Month",
    list(range(1, 13)),
    index=11,  # Default: December 2026 (matches seeded sample leaves)
    format_func=lambda m: calendar.month_name[m]
)

if st.sidebar.button("⚡ Generate / Refresh Roster", type="primary", use_container_width=True):
    count = generate_monthly_roster(selected_year, selected_month)
    st.sidebar.success(f"Generated {count} roster entries for {calendar.month_name[selected_month]} {selected_year}.")

page = st.sidebar.radio(
    "Navigation",
    [
        "1. Conflict Radar & Dashboard",
        "2. Monthly Roster Grid (Live Edit)",
        "3. Leaves & Public Holidays",
        "4. Brands & Allocations",
        "5. Team & Pods",
    ]
)

conn = get_connection()
_, num_days = calendar.monthrange(selected_year, selected_month)
start_str = f"{selected_year}-{selected_month:02d}-01"
end_str = f"{selected_year}-{selected_month:02d}-{num_days:02d}"

# Auto-generate roster if empty for selected month
existing_count = conn.execute(
    "SELECT COUNT(*) FROM roster_entries WHERE roster_date BETWEEN ? AND ?", (start_str, end_str)
).fetchone()[0]
if existing_count == 0:
    generate_monthly_roster(selected_year, selected_month)

# ==========================================
# VIEW 1: CONFLICT RADAR & DASHBOARD
# ==========================================
if page == "1. Conflict Radar & Dashboard":
    st.title(f"🚨 Conflict Radar — {calendar.month_name[selected_month]} {selected_year}")

    conflicts = detect_conflicts(selected_year, selected_month)
    df_conf = pd.DataFrame(conflicts)

    total_emps = conn.execute("SELECT COUNT(*) FROM employees WHERE active = 1").fetchone()[0]
    total_brands = conn.execute("SELECT COUNT(*) FROM brands").fetchone()[0]
    hard_cnt = len(df_conf[df_conf["Severity"].str.startswith("HARD")]) if not df_conf.empty else 0
    soft_cnt = len(df_conf[df_conf["Severity"].str.startswith("SOFT")]) if not df_conf.empty else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Active Employees", total_emps)
    c2.metric("Managed Brands", total_brands)
    c3.metric("Hard Conflicts (0 Coverage)", hard_cnt)
    c4.metric("Soft Conflicts (Understaffed)", soft_cnt)

    st.divider()
    if df_conf.empty:
        st.success("Zero coverage conflicts detected for this month!")
    else:
        col_f1, col_f2 = st.columns(2)
        pod_filter = col_f1.multiselect("Filter by Pod", sorted(df_conf["Pod"].unique()), default=sorted(df_conf["Pod"].unique()))
        sev_filter = col_f2.multiselect("Filter by Severity", sorted(df_conf["Severity"].unique()), default=sorted(df_conf["Severity"].unique()))

        filtered = df_conf[df_conf["Pod"].isin(pod_filter) & df_conf["Severity"].isin(sev_filter)]
        st.dataframe(filtered, use_container_width=True, hide_index=True)

        csv = filtered.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Download Conflict Report (CSV)", csv, f"conflicts_{selected_year}_{selected_month:02d}.csv", "text/csv")

# ==========================================
# VIEW 2: MONTHLY ROSTER GRID (LIVE EDIT)
# ==========================================
elif page == "2. Monthly Roster Grid (Live Edit)":
    st.title(f"🗓️ Monthly Roster Grid — {calendar.month_name[selected_month]} {selected_year}")

    pods = pd.read_sql_query("SELECT id, name FROM pods", conn)
    pod_choice = st.selectbox("Filter by Pod", ["All Pods"] + pods["name"].tolist())

    query = """
        SELECT e.id AS emp_id, e.name AS Employee, p.name AS Pod, r.roster_date, r.status
        FROM roster_entries r
        JOIN employees e ON r.employee_id = e.id
        JOIN pods p ON e.pod_id = p.id
        WHERE r.roster_date BETWEEN ? AND ?
    """
    params = [start_str, end_str]
    if pod_choice != "All Pods":
        query += " AND p.name = ?"
        params.append(pod_choice)

    df_roster = pd.read_sql_query(query, conn, params=params)
    status_short = {
        "WORKING": "W",
        "WEEKLY_OFF": "WO",
        "PUBLIC_HOLIDAY": "PH",
        "LEAVE": "L",
        "COMP_OFF": "CO"
    }
    df_roster["Code"] = df_roster["status"].map(status_short).fillna(df_roster["status"])
    df_roster["Day"] = pd.to_datetime(df_roster["roster_date"]).dt.strftime("%d %a")

    pivot = df_roster.pivot(index=["Pod", "Employee"], columns="Day", values="Code").fillna("")

    def color_cell(val):
        colors = {
            "W": "background-color: #d4edda; color: #155724;",
            "WO": "background-color: #e2e3e5; color: #383d41;",
            "PH": "background-color: #cce5ff; color: #004085;",
            "L": "background-color: #f8d7da; color: #721c24;",
            "CO": "background-color: #fff3cd; color: #856404;",
        }
        return colors.get(val, "")

    st.caption("Legend: **W** = Working | **WO** = Weekly Off | **PH** = Public Holiday | **L** = Leave | **CO** = Comp-Off")
    st.dataframe(pivot.style.map(color_cell), use_container_width=True, height=520)

    csv_roster = pivot.to_csv().encode("utf-8")
    st.download_button("⬇️ Export Roster (CSV)", csv_roster, f"roster_{selected_year}_{selected_month:02d}.csv", "text/csv")

    st.divider()
    st.subheader("✏️ Live Override (Swap Shift / Mark Working)")
    emps_df = pd.read_sql_query("SELECT id, name FROM employees WHERE active = 1 ORDER BY name", conn)
    c1, c2, c3, c4 = st.columns([2, 2, 2, 1])
    sel_emp_name = c1.selectbox("Employee", emps_df["name"].tolist())
    sel_date = c2.date_input("Date", value=date(selected_year, selected_month, 1), min_value=date(selected_year, selected_month, 1), max_value=date(selected_year, selected_month, num_days))
    sel_status = c3.selectbox("New Status", ["WORKING", "WEEKLY_OFF", "LEAVE", "COMP_OFF", "PUBLIC_HOLIDAY"])
    if c4.button("Update", type="primary", use_container_width=True):
        emp_id = int(emps_df.loc[emps_df["name"] == sel_emp_name, "id"].iloc[0])
        update_roster_entry(sel_date.isoformat(), emp_id, sel_status)
        st.success(f"Updated {sel_emp_name} on {sel_date.isoformat()} to {sel_status}.")
        st.rerun()

# ==========================================
# VIEW 3: LEAVES & PUBLIC HOLIDAYS
# ==========================================
elif page == "3. Leaves & Public Holidays":
    st.title("🏖️ Leaves & Public Holidays")
    tab1, tab2 = st.tabs(["Employee Leaves / Comp-Offs", "Public Holidays"])

    with tab1:
        emps_df = pd.read_sql_query("SELECT id, name FROM employees WHERE active = 1 ORDER BY name", conn)
        with st.form("add_leave_form"):
            c1, c2, c3, c4 = st.columns(4)
            l_emp = c1.selectbox("Employee", emps_df["name"].tolist())
            l_date = c2.date_input("Date", value=date(selected_year, selected_month, 10))
            l_type = c3.selectbox("Type", ["PLANNED_LEAVE", "SICK_LEAVE", "COMP_OFF"])
            l_notes = c4.text_input("Notes", placeholder="Optional reason")
            if st.form_submit_button("Add Leave / Comp-Off"):
                eid = int(emps_df.loc[emps_df["name"] == l_emp, "id"].iloc[0])
                conn.execute("""
                    INSERT INTO availability_events (employee_id, event_date, event_type, status, notes)
                    VALUES (?, ?, ?, 'APPROVED', ?)
                    ON CONFLICT(employee_id, event_date) DO UPDATE SET event_type=excluded.event_type, notes=excluded.notes
                """, (eid, l_date.isoformat(), l_type, l_notes))
                conn.commit()
                generate_monthly_roster(l_date.year, l_date.month)
                st.success(f"Saved {l_type} for {l_emp} on {l_date.isoformat()} and refreshed roster.")
                st.rerun()

        df_leaves = pd.read_sql_query("""
            SELECT a.id, e.name AS Employee, a.event_date AS Date, a.event_type AS Type, a.notes AS Notes
            FROM availability_events a
            JOIN employees e ON a.employee_id = e.id
            ORDER BY a.event_date DESC
        """, conn)
        st.dataframe(df_leaves, use_container_width=True, hide_index=True)

    with tab2:
        with st.form("add_holiday_form"):
            c1, c2 = st.columns(2)
            h_date = c1.date_input("Holiday Date", value=date(selected_year, selected_month, 25))
            h_name = c2.text_input("Holiday Name", placeholder="e.g., Diwali")
            if st.form_submit_button("Add Public Holiday") and h_name.strip():
                conn.execute(
                    "INSERT OR REPLACE INTO public_holidays (holiday_date, name) VALUES (?, ?)",
                    (h_date.isoformat(), h_name.strip())
                )
                conn.commit()
                generate_monthly_roster(h_date.year, h_date.month)
                st.success(f"Added {h_name} ({h_date.isoformat()}) and refreshed roster.")
                st.rerun()

        df_hols = pd.read_sql_query("SELECT holiday_date AS Date, name AS Holiday FROM public_holidays ORDER BY holiday_date", conn)
        st.dataframe(df_hols, use_container_width=True, hide_index=True)

# ==========================================
# VIEW 4: BRANDS & ALLOCATIONS
# ==========================================
elif page == "4. Brands & Allocations":
    st.title("🏷️ Brands, Processes & Allocations")
    df_alloc = pd.read_sql_query("""
        SELECT p.name AS Pod, b.name AS Brand, bp.process_name AS Process,
               bp.operating_rule AS Operating_Rule, bp.min_coverage AS Min_Coverage,
               GROUP_CONCAT(e.name, ', ') AS Assigned_Employees
        FROM brand_processes bp
        JOIN brands b ON bp.brand_id = b.id
        JOIN pods p ON b.pod_id = p.id
        LEFT JOIN allocations a ON bp.id = a.brand_process_id
        LEFT JOIN employees e ON a.employee_id = e.id
        GROUP BY bp.id
        ORDER BY p.id, b.name, bp.process_name
    """, conn)
    st.dataframe(df_alloc, use_container_width=True, hide_index=True)

# ==========================================
# VIEW 5: TEAM & PODS
# ==========================================
elif page == "5. Team & Pods":
    st.title("👥 Team & Pods")
    days_map = {0: "Mon", 1: "Tue", 2: "Wed", 3: "Thu", 4: "Fri", 5: "Sat", 6: "Sun"}
    df_team = pd.read_sql_query("""
        SELECT e.id, e.name AS Name, p.name AS Pod, e.role AS Role, e.preferred_off_day
        FROM employees e
        JOIN pods p ON e.pod_id = p.id
        WHERE e.active = 1
        ORDER BY p.id, e.is_pod_lead DESC, e.name
    """, conn)
    df_team["Preferred Weekly Off"] = df_team["preferred_off_day"].map(days_map)
    st.dataframe(df_team.drop(columns=["preferred_off_day"]), use_container_width=True, hide_index=True)

    st.subheader("Update Employee Weekly Off Day")
    c1, c2, c3 = st.columns([2, 2, 1])
    u_emp = c1.selectbox("Select Employee", df_team["Name"].tolist())
    u_day = c2.selectbox("New Weekly Off", list(days_map.values()), index=6)
    if c3.button("Save", type="primary", use_container_width=True):
        rev_days = {v: k for k, v in days_map.items()}
        eid = int(df_team.loc[df_team["Name"] == u_emp, "id"].iloc[0])
        conn.execute("UPDATE employees SET preferred_off_day = ? WHERE id = ?", (rev_days[u_day], eid))
        conn.commit()
        generate_monthly_roster(selected_year, selected_month)
        st.success(f"Updated {u_emp}'s weekly off to {u_day} and refreshed roster.")
        st.rerun()

conn.close()