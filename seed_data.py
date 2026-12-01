import sqlite3
from database import get_connection, init_db

def seed_database():
    init_db()
    conn = get_connection()
    cur = conn.cursor()

    # Clear existing data for a clean reset
    tables = [
        "roster_entries", "availability_events", "public_holidays",
        "allocations", "brand_processes", "brands", "employees", "pods"
    ]
    for t in tables:
        cur.execute(f"DELETE FROM {t}")
        cur.execute(f"DELETE FROM sqlite_sequence WHERE name='{t}'")

    # 1. Pods
    pods = [
        ("Pod Alpha (Beauty & Wellness)", "Aarav Mehta"),
        ("Pod Beta (Apparel & Lifestyle)", "Priya Nair"),
        ("Pod Gamma (Electronics & Home)", "Rohan Kulkarni"),
        ("Pod Delta (Food & Nutrition)", "Sneha Iyer"),
    ]
    cur.executemany("INSERT INTO pods (name, lead_name) VALUES (?, ?)", pods)

    # 2. 32 Employees (4 Pod Leads + 28 Specialists)
    # preferred_off_day: 0=Mon, 1=Tue, 2=Wed, 3=Thu, 4=Fri, 5=Sat, 6=Sun
    employees = [
        # Pod 1 (IDs 1-8)
        ("Aarav Mehta", 1, "Pod Lead", 6, 1),
        ("Ananya Sharma", 1, "CX Specialist", 6, 0),
        ("Kabir Verma", 1, "CX Specialist", 5, 0),
        ("Meera Joshi", 1, "CX Specialist", 6, 0),
        ("Siddharth Rao", 1, "CX Specialist", 0, 0),
        ("Ishita Patel", 1, "CX Specialist", 6, 0),
        ("Devansh Gupta", 1, "CX Specialist", 2, 0),
        ("Riya Desai", 1, "CX Specialist", 6, 0),
        # Pod 2 (IDs 9-16)
        ("Priya Nair", 2, "Pod Lead", 6, 1),
        ("Arjun Malhotra", 2, "CX Specialist", 6, 0),
        ("Neha Kapoor", 2, "CX Specialist", 1, 0),
        ("Vikram Singh", 2, "CX Specialist", 6, 0),
        ("Pooja Reddy", 2, "CX Specialist", 3, 0),
        ("Karan Bhatia", 2, "CX Specialist", 6, 0),
        ("Tanvi Kulkarni", 2, "CX Specialist", 4, 0),
        ("Aditya Jain", 2, "CX Specialist", 6, 0),
        # Pod 3 (IDs 17-24)
        ("Rohan Kulkarni", 3, "Pod Lead", 6, 1),
        ("Nikhil Chawla", 3, "CX Specialist", 6, 0),
        ("Shreya Banerjee", 3, "CX Specialist", 5, 0),
        ("Varun Menon", 3, "CX Specialist", 6, 0),
        ("Kriti Agarwal", 3, "CX Specialist", 2, 0),
        ("Harshvardhan Roy", 3, "CX Specialist", 6, 0),
        ("Divya Pillai", 3, "CX Specialist", 0, 0),
        ("Manish Tiwari", 3, "CX Specialist", 6, 0),
        # Pod 4 (IDs 25-32)
        ("Sneha Iyer", 4, "Pod Lead", 6, 1),
        ("Rahul Saxena", 4, "CX Specialist", 6, 0),
        ("Sanya Mirza", 4, "CX Specialist", 1, 0),
        ("Pranav Gokhale", 4, "CX Specialist", 6, 0),
        ("Aishwarya Shenoy", 4, "CX Specialist", 3, 0),
        ("Yashwant Pawar", 4, "CX Specialist", 6, 0),
        ("Nandini Rao", 4, "CX Specialist", 4, 0),
        ("Kunal Deshmukh", 4, "CX Specialist", 6, 0),
    ]
    cur.executemany(
        "INSERT INTO employees (name, pod_id, role, preferred_off_day, is_pod_lead) VALUES (?, ?, ?, ?, ?)",
        employees
    )

    # 3. 20 Brands (16 Single-Resource = 80%, 4 Multi-Resource = 20%)
    brands_data = [
        # 16 Single-Resource Brands (IDs 1-16)
        ("GlowCraft", 1), ("AromaVeda", 1), ("SkinPure", 1), ("LuxeLash", 1),
        ("ThreadLine", 2), ("SoleMate", 2), ("DrapedIn", 2), ("ModaVibe", 2),
        ("VoltEdge", 3), ("HomeHive", 3), ("PixelGear", 3), ("AuraLights", 3),
        ("NutriBite", 4), ("BrewBox", 4), ("SpiceRoute", 4), ("OatWorks", 4),
        # 4 Multi-Resource Brands (IDs 17-20)
        ("VelvetGlow", 1),     # 3 employees, separate processes
        ("UrbanKicks", 2),     # 3 employees, 2 share CS (min_coverage=2), 1 NDR
        ("TechNest", 3),       # 2 employees, separate processes
        ("PureBotanics", 4),   # 2 employees, overlapping CS + Retention
    ]
    cur.executemany("INSERT INTO brands (name, pod_id) VALUES (?, ?)", brands_data)

    # Helper to add process and link employees
    def add_process_and_alloc(brand_id, proc_name, rule, min_cov, emp_ids):
        cur.execute(
            "INSERT INTO brand_processes (brand_id, process_name, operating_rule, min_coverage) VALUES (?, ?, ?, ?)",
            (brand_id, proc_name, rule, min_cov)
        )
        bp_id = cur.lastrowid
        for eid in emp_ids:
            cur.execute(
                "INSERT OR IGNORE INTO allocations (employee_id, brand_process_id, is_primary) VALUES (?, ?, 1)",
                (eid, bp_id)
            )

    # Single-Resource Brands (1 dedicated employee handles all processes for that brand)
    single_brand_configs = [
        (1, 2, [("CS", "NO_SUNDAYS_HOLIDAYS"), ("NDR", "NO_SUNDAYS_HOLIDAYS")]),
        (2, 3, [("CS", "NO_HOLIDAYS"), ("ACC", "NO_SUNDAYS_HOLIDAYS")]),
        (3, 4, [("CS", "365_DAYS"), ("Retention", "NO_SUNDAYS_HOLIDAYS")]),  # Intentional 365 single-resource edge case
        (4, 5, [("CS", "NO_SUNDAYS_HOLIDAYS")]),
        (5, 10, [("CS", "NO_SUNDAYS_HOLIDAYS"), ("NDR", "NO_SUNDAYS_HOLIDAYS")]),
        (6, 11, [("CS", "NO_HOLIDAYS"), ("ACC", "NO_HOLIDAYS")]),
        (7, 12, [("CS", "NO_SUNDAYS_HOLIDAYS"), ("Retention", "NO_SUNDAYS_HOLIDAYS")]),
        (8, 13, [("CS", "365_DAYS")]),
        (9, 18, [("CS", "NO_SUNDAYS_HOLIDAYS"), ("NDR", "NO_SUNDAYS_HOLIDAYS")]),
        (10, 19, [("CS", "NO_HOLIDAYS")]),
        (11, 20, [("CS", "NO_SUNDAYS_HOLIDAYS"), ("ACC", "NO_SUNDAYS_HOLIDAYS")]),
        (12, 21, [("CS", "NO_SUNDAYS_HOLIDAYS")]),
        (13, 26, [("CS", "NO_SUNDAYS_HOLIDAYS"), ("NDR", "NO_SUNDAYS_HOLIDAYS")]),
        (14, 27, [("CS", "NO_HOLIDAYS"), ("Retention", "NO_SUNDAYS_HOLIDAYS")]),
        (15, 28, [("CS", "NO_SUNDAYS_HOLIDAYS")]),
        (16, 29, [("CS", "NO_SUNDAYS_HOLIDAYS"), ("ACC", "NO_SUNDAYS_HOLIDAYS")]),
    ]
    for b_id, emp_id, procs in single_brand_configs:
        for p_name, rule in procs:
            add_process_and_alloc(b_id, p_name, rule, 1, [emp_id])

    # Multi-Resource Brand 17: VelvetGlow (3 employees, separate processes)
    add_process_and_alloc(17, "CS", "365_DAYS", 1, [6])
    add_process_and_alloc(17, "ACC", "NO_HOLIDAYS", 1, [7])
    add_process_and_alloc(17, "NDR", "NO_SUNDAYS_HOLIDAYS", 1, [8])

    # Multi-Resource Brand 18: UrbanKicks (3 employees, 2 share CS with min_coverage=2, 1 NDR)
    add_process_and_alloc(18, "CS", "NO_HOLIDAYS", 2, [14, 15])
    add_process_and_alloc(18, "NDR", "NO_SUNDAYS_HOLIDAYS", 1, [16])

    # Multi-Resource Brand 19: TechNest (2 employees, separate processes)
    add_process_and_alloc(19, "CS", "365_DAYS", 1, [22])
    add_process_and_alloc(19, "NDR", "NO_SUNDAYS_HOLIDAYS", 1, [23])

    # Multi-Resource Brand 20: PureBotanics (2 employees sharing CS & Retention for 365-day staggered coverage)
    add_process_and_alloc(20, "CS", "365_DAYS", 1, [30, 31])
    add_process_and_alloc(20, "Retention", "NO_HOLIDAYS", 1, [30, 31])

    # Cross-brand allocation (Emp 24 & Emp 32 support extra processes to show multi-brand impact)
    add_process_and_alloc(12, "NDR", "NO_SUNDAYS_HOLIDAYS", 1, [24])
    add_process_and_alloc(15, "NDR", "NO_SUNDAYS_HOLIDAYS", 1, [32])

    # 4. Public Holidays
    holidays = [
        ("2026-12-25", "Christmas Day"),
        ("2027-01-01", "New Year's Day"),
        ("2027-01-26", "Republic Day"),
    ]
    cur.executemany("INSERT INTO public_holidays (holiday_date, name) VALUES (?, ?)", holidays)

    # 5. Sample Approved Leaves & Comp-Offs (triggers realistic conflicts for demo)
    events = [
        (2, "2026-12-10", "PLANNED_LEAVE", "APPROVED", "Family function"),      # Single-resource brand gap
        (14, "2026-12-15", "PLANNED_LEAVE", "APPROVED", "Personal leave"),      # UrbanKicks CS drops from 2 to 1
        (30, "2026-12-18", "COMP_OFF", "APPROVED", "Worked Sunday shift"),      # PureBotanics still covered by Emp 31
        (4, "2026-12-22", "SICK_LEAVE", "APPROVED", "Medical rest"),            # 365-day single-resource gap
    ]
    cur.executemany(
        "INSERT INTO availability_events (employee_id, event_date, event_type, status, notes) VALUES (?, ?, ?, ?, ?)",
        events
    )

    conn.commit()
    conn.close()
    print("Seeded 4 pods, 32 employees, 20 brands (16 single-resource, 4 multi-resource), holidays, and sample leaves.")

if __name__ == "__main__":
    seed_database()