---
marp: true
theme: default
paginate: true
---

# SmartCampus AI
### Intelligent Classroom Discovery & Booking System

- **Stack:** Python, Streamlit, SQLite, Google Gemini API
- **Repository:** `https://github.com/sushmitha-m-g/SmartCampusAI`

---

## 1. Problem Statement

- Campus classroom scheduling often relies on manual spreadsheets or disconnected forms.
- **Common pain points:**
  - Hard to check real-time availability across buildings, floors, capacity, and equipment.
  - Double-booking risks when two users book the same slot concurrently.
  - No conversational interface to ask natural-language queries like *"Find a room with a projector for 60 students tomorrow 10–11"*.
  - Lack of unified audit trails and role-based booking permissions.

---

## 2. Solution: SmartCampus AI

A unified web application combining:
1. **Interactive Classroom & Booking Portal** built with Streamlit.
2. **Natural-Language AI Assistant** powered by Google Gemini with structured tool calling.
3. **Strict Business Rules & Concurrency Control** in Python + SQLite.
4. **Role-Based Access & Audit Logging** for accountability.

---

## 3. User Roles & Permissions

| Role | Search Rooms | View Bookings | Create / Cancel Bookings | Admin Panel & All Logs |
| :--- | :---: | :---: | :---: | :---: |
| **Student** | Yes | Own only | Only if `can_book = 1` | No |
| **Lecturer** | Yes | Own only | Yes | No |
| **Administrator** | Yes | All users | Yes | Yes |

- Passwords hashed with **bcrypt** (`8–72` bytes).
- Permissions are re-verified from SQLite on every action via `services.require()`.

---

## 4. System Architecture

```mermaid
flowchart LR
  UI[Streamlit UI: app.py] --> S[Business Rules: services.py]
  UI --> A[AI Controller: agent.py]
  A <--> G[Google Gemini API]
  A --> S
  S --> D[(SQLite Database: db.py)]
```

- **4-file modular core:** `app.py` (UI), `agent.py` (LLM loop), `services.py` (rules & auth), `db.py` (schema & seed).
- Both the UI and the AI Assistant go through `services.py`, ensuring identical validation.

---

## 5. How the AI Assistant Works (Safe Tool Calling)

1. User asks a question in **AI Assistant** (e.g., *"Book Room 204 in Main Building tomorrow 10–11 for 30 students"*).
2. `agent.py` sends the prompt, system instructions, and **8 declared tools** to Gemini (`gemini-3.1-flash-lite` default, up to 8 tool rounds):
   - `search_classrooms`, `check_classroom_availability`, `check_overlapping`
   - `get_classroom_details`, `list_time_slots`, `find_alternative_classrooms`
   - `get_booking_details`, `create_booking`
3. **Human-in-the-loop safety:** `create_booking` only stages a `pending` request in `st.session_state`.
4. The booking is written to SQLite **only when the user clicks Confirm booking**.

---

## 6. Database Schema & Conflict Prevention

- **6 SQLite tables** (`db.py`):
  - `users`, `classrooms`, `time_slots`, `bookings`, `activity_logs`, `chat_messages`
- **Dynamic Room Status (`current_status`):**
  - Stored statuses: `Available`, `Maintenance`, `Out of Service`
  - Derived live from confirmed bookings: `Occupied` (active now) or `Reserved` (upcoming)
- **Race-Condition Protection:**
  - Write transactions use `BEGIN IMMEDIATE` and re-check `overlaps()` right before `INSERT`.

---

## 7. Application Pages

- **Dashboard:** Live classroom status metrics and upcoming bookings summary.
- **AI Assistant:** Conversational search, availability checks, alternatives, and booking confirmation.
- **Classrooms:** Multi-filter search (building, room number, capacity, floor, status, equipment, date, time slot).
- **Bookings:** Slot-based booking form with automatic alternative suggestions on conflict, history, and cancellation.
- **Profile:** Update name, department, and assigned building.
- **Activity Log:** Per-user (or all-user for Admins) audit trail of bookings, admin edits, and AI tool calls.
- **Administration:** Manage classrooms, time slots, and user roles/booking access.

---

## 8. Testing & Verification

- **Automated Test Suite (`tests/test_rules.py`):**
  - Student booking restriction (`PermissionError`)
  - Conflict detection, alternative room discovery, and cancellation
  - Maintenance room rejection & required building validation
  - AI `create_booking` tool safety (stages `pending` without writing to DB)
  - Admin-only slot management enforcement
  - Chat history turn normalization & time-format validation
- Run anytime with: `python -m pytest`

---

## 9. Demo Flow & Future Scope

**Quick Demo:**
1. Sign in as **Lecturer** (`lecturer@campus.edu`).
2. Ask AI: *"Find a room in Main Building for 60 students tomorrow 10:00-11:00"*.
3. Prepare a booking for Room 204 and click **Confirm booking**.
4. Try booking Room 301 at the same time to see conflict detection & alternatives.

**Future Enhancements:**
- Email verification for self-registration
- Recurring/multi-slot bookings and calendar export (`.ics`)
- Streaming AI responses and LangGraph-based multi-step workflows
