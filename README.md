# SmartCampus AI

## Documentation
- [Running Guide (Clone to Streamlit Run)](RUNNING_GUIDE.md)
- [Software Requirements Specification (SRS)](SRS.md)
- [Presentation Slides](PRESENTATION.md)

## Run on Windows 11 (PowerShell, inside the unzipped folder)
    & (Get-Command python3).Source -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    copy .env.example .env      # then add GEMINI_API_KEY and SEED_PASSWORD
    python db.py
    streamlit run app.py
Tests: `python -m pytest`

Sample logins: admin@campus.edu, lecturer@campus.edu, student@campus.edu (password: SEED_PASSWORD).

## Architecture
```mermaid
flowchart LR
  UI[Streamlit app.py] --> S[services.py: rules and permissions]
  UI --> A[agent.py: controller]
  A <--> G[Gemini API]
  A --> S
  S --> D[(SQLite, db.py)]
```
Fewer files than the brief suggested, so a beginner can follow them.

## How it works
- Gemini only requests tools. `agent.py` runs them (at most 8 rounds) as the signed-in user.
- The assistant cannot book. It prepares a request; your Confirm click books it.
- Classroom status is stored; Reserved and Occupied are also derived from bookings.
- A write transaction rechecks overlaps before inserting a booking.
- One booking covers one admin-defined time slot.
- Chat history is saved per user.

## Database
users, classrooms, time_slots, bookings, activity_logs, chat_messages (see db.py).

## Demo
1. "Find a room for 60 students tomorrow 10-11" (it asks for the building).
2. As lecturer, book Main Building 204, then press Confirm.
3. Book 301 tomorrow 10:00 (conflict, alternatives).
4. As student, ask to book (refused).
5. Book 302 (maintenance, refused).
6. As admin, change a room's status, then open Activity Log.

## Later
An agent framework such as LangGraph could replace the loop in `agent.py`. Self-registration does not verify email
or a person's claim to be a lecturer, so add verification before real use.
