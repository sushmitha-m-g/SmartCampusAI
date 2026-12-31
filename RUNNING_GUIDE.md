# SmartCampus AI — Complete Running Guide

This guide walks you through running **SmartCampus AI** from cloning the repository to opening the app in your browser, including **exactly which interface/terminal to use for each step**.

---

## Prerequisites

- **Git** installed ([git-scm.com](https://git-scm.com/))
- **Python 3.11+** installed (tested with Python 3.13)
- A **Google Gemini API key** from Google AI Studio

---

## Step 1: Clone the Repository

**Where to run:** **Windows PowerShell** (or **VS Code Integrated Terminal** / **macOS or Linux Terminal**)

Navigate to the folder where you want to store the project, then clone it and enter the project directory:

```powershell
git clone https://github.com/sushmitha-m-g/SmartCampusAI.git
cd SmartCampusAI
```

*(If your local folder is named `SmartCampus-AI`, `cd` into that folder instead.)*

---

## Step 2: Create and Activate a Virtual Environment

**Where to run:** **Same PowerShell / Terminal window** inside the project root folder

### On Windows (PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

> If PowerShell blocks script execution, run this once in the same PowerShell window and retry activation:
> ```powershell
> Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
> ```

### On macOS / Linux (bash or zsh Terminal)
```bash
python3 -m venv .venv
source .venv/bin/activate
```

When active, your terminal prompt will start with `(.venv)`.

---

## Step 3: Install Dependencies

**Where to run:** **Activated `.venv` PowerShell / Terminal window** (inside the project root)

```powershell
python -m pip install -r requirements.txt
```

This installs `streamlit`, `google-genai`, `bcrypt`, `python-dotenv`, `tzdata`, and `pytest`.

---

## Step 4: Configure Environment Variables (`.env`)

**Where to run:**
1. Copy the template in **PowerShell / Terminal**:
   - **Windows PowerShell:**
     ```powershell
     copy .env.example .env
     ```
   - **macOS / Linux Terminal:**
     ```bash
     cp .env.example .env
     ```
2. Open `.env` in **VS Code / Notepad / any text editor** and fill in your values:
   ```env
   GEMINI_API_KEY=your_actual_gemini_api_key
   GEMINI_MODEL=gemini-3.1-flash-lite
   APP_TIMEZONE=Asia/Kolkata
   DATABASE_PATH=smartcampus.db
   # Password for the sample accounts (8+ characters)
   SEED_PASSWORD=YourPassword123
   ```

---

## Step 5: Initialize and Seed the Database

**Where to run:** **Activated `.venv` PowerShell / Terminal window** (inside the project root)

```powershell
python db.py
```

This creates `smartcampus.db` with 6 tables, 5 sample classrooms, 10 time slots (`08:00`–`18:00`), 1 sample booking, and 3 sample accounts:
- **Administrator:** `admin@campus.edu`
- **Lecturer:** `lecturer@campus.edu`
- **Student:** `student@campus.edu`
- **Password:** the `SEED_PASSWORD` you set in `.env` (or the random password printed in the terminal if `SEED_PASSWORD` was left blank).

---

## Step 6: Run Automated Tests (Optional, Recommended)

**Where to run:** **Activated `.venv` PowerShell / Terminal window**

```powershell
python -m pytest
```

You should see all tests in `tests/test_rules.py` pass.

---

## Step 7: Run the Streamlit App

**Where to run:** **Activated `.venv` PowerShell / Terminal window**

```powershell
streamlit run app.py
```

Keep this terminal window open while using the app (press `Ctrl+C` in this terminal when you want to stop the server).

---

## Step 8: Open the Application

**Where to open:** **Web Browser** (Chrome, Edge, Firefox, etc.)

Streamlit usually opens the browser automatically. If it does not, open:

- `http://localhost:8501`

Sign in using one of the sample accounts or create a new Student/Lecturer account under the **Create account** tab.

---

## Quick Interface Summary

| Step | Interface to Use | Command / Action |
| :--- | :--- | :--- |
| Clone & `cd` | PowerShell / Terminal | `git clone ...` then `cd SmartCampusAI` |
| Virtual env | PowerShell / Terminal | `python -m venv .venv` & `.venv\Scripts\Activate.ps1` |
| Install packages | PowerShell / Terminal (`.venv` active) | `python -m pip install -r requirements.txt` |
| Create `.env` | PowerShell / Terminal + Text Editor | `copy .env.example .env` then edit `.env` |
| Seed database | PowerShell / Terminal (`.venv` active) | `python db.py` |
| Run tests | PowerShell / Terminal (`.venv` active) | `python -m pytest` |
| Start app | PowerShell / Terminal (`.venv` active) | `streamlit run app.py` |
| Use app | Web Browser | Open `http://localhost:8501` |

---

## Troubleshooting

- **`GEMINI_API_KEY` error in AI Assistant:** Ensure `.env` exists in the project root with a valid `GEMINI_API_KEY`, then restart `streamlit run app.py`.
- **`Wrong email or password` on sample logins:** If `smartcampus.db` was created before you set `SEED_PASSWORD` in `.env`, delete `smartcampus.db` and re-run `python db.py`.
- **Port 8501 already in use:** Run `streamlit run app.py --server.port 8502` and open `http://localhost:8502`.
