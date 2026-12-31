# Software Requirements Specification (SRS)
## SmartCampus AI — Intelligent Classroom Discovery & Booking System

**Version:** 1.0  
**Date:** 2026-12-31  
**Repository:** `https://github.com/sushmitha-m-g/SmartCampusAI`

---

## 1. Introduction

### 1.1 Purpose
This Software Requirements Specification (SRS) defines the functional, non-functional, data, and interface requirements for **SmartCampus AI**, a web-based classroom management and AI-assisted room booking application.

### 1.2 Scope
SmartCampus AI enables campus users (Students, Lecturers, and Administrators) to:
- Search classrooms by building, floor, capacity, equipment, status, date, and time slot.
- View real-time derived classroom availability (`Available`, `Reserved`, `Occupied`, `Maintenance`, `Out of Service`).
- Book and cancel 1-hour (or admin-configured) time slots with overlap prevention.
- Interact with a Gemini-powered AI Assistant that queries live database records and stages booking requests for explicit user confirmation.
- Audit system actions and AI tool invocations via an Activity Log.
- Administer classrooms, time slots, and user permissions.

### 1.3 Definitions and Acronyms
| Term | Definition |
| :--- | :--- |
| **RBAC** | Role-Based Access Control (`Student`, `Lecturer`, `Administrator`) |
| **Slot** | An admin-configured time window (`start_time` to `end_time` in `HH:MM` 24-hour format) |
| **Pending Booking** | A validated booking request staged in session state awaiting explicit user confirmation |
| **UI** | Streamlit web interface (`app.py`) |

---

## 2. Overall Description

### 2.1 Product Perspective
SmartCampus AI is a self-contained Python web application with four core modules:
- `app.py` — Streamlit presentation layer and session management.
- `services.py` — Centralized business rules, authorization, and database operations.
- `agent.py` — Google Gemini API tool-calling controller and chat history manager.
- `db.py` — SQLite schema initialization, transaction context manager, and sample data seeder.

### 2.2 User Classes and Characteristics
1. **Student:** Can search classrooms, view own bookings, view own activity logs, and use the AI Assistant. Cannot create bookings unless explicitly granted `can_book = 1` by an Administrator.
2. **Lecturer:** Can search classrooms, create/cancel own bookings, view own activity logs, and use the AI Assistant to search and prepare bookings.
3. **Administrator:** Full access to all Lecturer capabilities plus viewing all users' bookings and activity logs, managing classrooms, configuring time slots, and updating user roles/booking permissions.

### 2.3 Operating Environment
- **OS:** Windows 10/11, macOS, or Linux.
- **Runtime:** Python 3.11+ (tested on Python 3.13).
- **Database:** SQLite (local file `smartcampus.db`, configurable via `DATABASE_PATH`).
- **External API:** Google Gemini API (`google-genai` SDK) over HTTPS.
- **Browser:** Any modern web browser supported by Streamlit.

### 2.4 Design and Implementation Constraints
- All business rules and permission checks must be routed through `services.py` for both the UI and the AI Assistant.
- The AI Assistant must **never** directly insert a booking into the database; it may only stage a `pending` booking that requires an explicit UI button click (`Confirm booking`).
- Passwords must be 8–72 bytes and hashed using `bcrypt`.
- Timezone calculations default to `Asia/Kolkata` (configurable via `APP_TIMEZONE`).

---

## 3. System Features and Functional Requirements

### 3.1 Authentication and Account Management
- **FR-1.1:** Users shall be able to register as `Student` or `Lecturer` with name, unique email (lowercased), password (8–72 bytes), and optional department.
- **FR-1.2:** Registration shall reject `Administrator` self-registration (`PermissionError`) and duplicate emails (`ValueError`).
- **FR-1.3:** Users shall sign in with email and password verified against stored `bcrypt` hashes.
- **FR-1.4:** Signed-in users shall be able to update their `name`, `department`, and assigned `building` on the Profile page.
- **FR-1.5:** Every protected operation shall re-read the user record from SQLite (`services.require`) rather than trusting client/session state alone.

### 3.2 Classroom Search and Dynamic Status
- **FR-2.1:** Classroom search shall require a `building` name and support optional filters: `min_capacity`, `equipment` (list/comma-separated), `floor`, `room_number`, `status`, and availability window (`day`, `start`, `end`).
- **FR-2.2:** Classroom `current_status` shall return `Maintenance` or `Out of Service` when stored as such; otherwise it shall compute `Occupied` (active confirmed booking now), `Reserved` (future confirmed booking), or `Available`.
- **FR-2.3:** `is_free()` shall validate `YYYY-MM-DD` dates, 24-hour `HH:MM` times, `start < end`, blocked room statuses, and confirmed booking overlaps.

### 3.3 Bookings and Conflict Handling
- **FR-3.1:** Only Lecturers, Administrators, or Students with `can_book = 1` may create bookings.
- **FR-3.2:** A booking shall require an active `slot_id`, a future date/time, a non-blocked classroom, `1 <= students <= capacity`, required equipment match, non-empty `purpose`, and `confirmed=True`.
- **FR-3.3:** Write transactions shall use SQLite `BEGIN IMMEDIATE` and re-verify `overlaps()` before insertion to prevent double-booking race conditions.
- **FR-3.4:** When a booking fails or is unavailable, `find_alternatives()` shall return other suitable free rooms in the same building (accessible to all signed-in users).
- **FR-3.5:** Users may cancel their own `Confirmed` bookings (Administrators may cancel any `Confirmed` booking). Past confirmed bookings display as `Completed`.

### 3.4 AI Assistant
- **FR-4.1:** The AI Assistant shall persist per-user chat history in `chat_messages` and normalize message turns (`build_contents`) for Gemini.
- **FR-4.2:** The AI Assistant shall have access to 8 function declarations: `search_classrooms`, `check_classroom_availability`, `check_overlapping`, `get_classroom_details`, `list_time_slots`, `create_booking`, `find_alternative_classrooms`, and `get_booking_details`.
- **FR-4.3:** The tool-calling loop shall execute at most 8 iterations per user prompt and log each tool invocation to `activity_logs`.
- **FR-4.4:** Calling the `create_booking` tool shall validate the request via `check_request()` and store `state["pending"]`, requiring the user to click **Confirm booking** or **Discard** in the UI.

### 3.5 Activity Logging and Administration
- **FR-5.1:** Key mutations (`set_user_access`, `save_slot`, `save_classroom`, `create_booking`, `cancel_booking`) and AI tool calls shall be recorded in `activity_logs`.
- **FR-5.2:** Non-admin users shall view only their own activity logs; Administrators shall view up to the latest 100 logs across all users.
- **FR-5.3:** Administrators shall be able to add/update classrooms, add/toggle time slots, and update user roles and student `can_book` permissions (except changing their own role).

---

## 4. External Interface Requirements

### 4.1 User Interface
- Built with Streamlit (`app.py`) using a sidebar navigation radio (`Dashboard`, `AI Assistant`, `Classrooms`, `Bookings`, `Profile`, `Activity Log`, and `Administration` for admins) and theme configuration in `.streamlit/config.toml`.

### 4.2 Software / API Interfaces
- **Google Gemini API:** Accessed via `google.genai.Client` using `GEMINI_API_KEY` and `GEMINI_MODEL` (default `gemini-3.1-flash-lite`) with a 30-second HTTP timeout.
- **SQLite:** Accessed via Python's built-in `sqlite3` module with `PRAGMA foreign_keys=ON`.

---

## 5. Data Requirements (Database Schema)

| Table | Purpose | Key Columns |
| :--- | :--- | :--- |
| `users` | User accounts & permissions | `user_id` (PK), `email` (UNIQUE), `password_hash`, `role`, `can_book` |
| `classrooms` | Room inventory | `classroom_id` (PK), `building` + `room_number` (UNIQUE), `floor`, `capacity`, `equipment`, `status` |
| `time_slots` | Bookable time windows | `slot_id` (PK), `start_time` + `end_time` (UNIQUE), `is_active` |
| `bookings` | Room reservations | `booking_id` (PK), `classroom_id` (FK), `user_id` (FK), `booking_date`, `start_time`, `end_time`, `booking_status` |
| `activity_logs` | Audit trail | `log_id` (PK), `user_id`, `action`, `details`, `timestamp` |
| `chat_messages` | Per-user AI chat history | `message_id` (PK), `user_id`, `role`, `content`, `created_at` |

---

## 6. Non-Functional Requirements

- **Security:** `bcrypt` password hashing, parameterized SQL queries, server-side role re-verification on every service call, and secrets stored in `.env` (git-ignored).
- **Concurrency & Data Integrity:** Foreign-key enforcement (`PRAGMA foreign_keys=ON`), `CHECK` constraints, and `BEGIN IMMEDIATE` locking for writes.
- **Testability:** Core business rules and agent turn-building are covered by automated `pytest` tests (`tests/test_rules.py`).
