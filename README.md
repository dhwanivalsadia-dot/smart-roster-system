#  Smart Workforce Rostering & SLA Conflict Resolution System

An intelligent operations rostering and scheduling engine built to solve single-point-of-failure coverage gaps across multi-client D2C operations teams. Designed to balance non-negotiable operational SLAs, statutory leaves, public holidays, and pod-level skill redundancy.

---

##  Problem Overview

In high-growth e-commerce and agency setups, small operational pods manage multiple client brands with varying operational commitments:
- **365-Day Always-On:** Critical customer experience (CX) channels that cannot pause for weekends or national holidays.
- **Business Day Coverage:** Processes paused on public holidays or Sundays.
- **Dedicated vs. Shared Allocations:** 80% of brands are managed by single-resource specialists, creating immediate SLA failure when an employee takes planned or unplanned leave.

This system replaces manual, error-prone spreadsheets with an automated relational scheduling model that predicts coverage breaches and recommends load-balanced internal backups.

---

##  Key Features

1. **Rule-Based Shift Generation:** Automatically builds monthly shift rosters using preferred weekly-off days, holiday calendars, and approved leave events.
2. **Real-Time Conflict Radar:**
   - **Hard Conflicts (Zero Coverage):** Highlights processes where scheduled working capacity drops to 0.
   - **Soft Conflicts (Understaffed):** Flags multi-resource processes where staffing falls below the minimum required threshold.
3. **Smart Backup Recommendation Engine:** Evaluates same-pod peers working on the affected date, ranking specialists by lowest active process workload to prevent burnout before suggesting pod leads.
4. **Interactive Roster Grid:** Color-coded monthly calendar view with live shift override capabilities and instant conflict recalculation.
5. **Data Export:** Instant reporting in both CSV and structured Microsoft Excel (`.xlsx`) formats for workforce management reviews.

---

##  Tech Stack

- **Frontend & Dashboard:** Streamlit
- **Data Manipulation & Analytics:** Pandas, OpenPyXL
- **Database & Storage:** SQLite3 with relational foreign key enforcement
- **Language & Runtime:** Python 3.12

---

##  Database Architecture

The application runs on a normalized SQLite schema:
- `pods`: Operational groups and designated leads.
- `employees`: Team members, roles, active status, and preferred weekly off days.
- `brands`: Client accounts assigned to specific operational pods.
- `brand_processes`: Distinct brand workflows (CS, NDR, Retention, ACC) with coverage rules (`365_DAYS`, `NO_HOLIDAYS`, `NO_SUNDAYS_HOLIDAYS`) and minimum headcounts.
- `allocations`: M:N mapping between specialists and brand processes.
- `public_holidays`: Fixed and floating statutory non-working dates.
- `availability_events`: Approved planned leaves, comp-offs, and sick leaves.
- `roster_entries`: Generated and overridden daily shift statuses (`WORKING`, `WEEKLY_OFF`, `PUBLIC_HOLIDAY`, `LEAVE`, `COMP_OFF`).

---

##  Getting Started

### 1. Clone & Set Up Virtual Environment
```bash
git clone [https://github.com/dhwanivalsadia-dot/smart-roster-system.git](https://github.com/dhwanivalsadia-dot/smart-roster-system.git)
cd smart-roster-system
python -m venv venv
.\venv\Scripts\activate   # On Windows
source venv/bin/activate  # On macOS/Linux
pip install -r requirements.txt