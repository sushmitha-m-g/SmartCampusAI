"""All business rules. The UI and the AI agent both go through these functions."""
import os, sqlite3
from datetime import datetime, date
from zoneinfo import ZoneInfo
import bcrypt
from db import connect

STATUSES = ["Available","Reserved","Occupied","Maintenance","Out of Service"]
BLOCKED = ("Maintenance","Out of Service")

def now():
    return datetime.now(ZoneInfo(os.getenv("APP_TIMEZONE","Asia/Kolkata"))).replace(tzinfo=None)

def rows(sql, args=()):
    with connect() as con:
        return [dict(r) for r in con.execute(sql, args)]

def log(con, uid, action, details=""):
    con.execute("INSERT INTO activity_logs(user_id,action,details) VALUES(?,?,?)", (uid, action, str(details)))

def require(user, *roles):
    """Re-read the user from the database so a stale or edited role is never trusted."""
    found = rows("SELECT user_id,name,email,role,department,building,can_book FROM users WHERE user_id=?",
                 (user["user_id"],))
    if not found or (roles and found[0]["role"] not in roles):
        raise PermissionError("You do not have permission to do this.")
    return found[0]

def can_book(user):
    u = require(user)
    return u["role"] != "Student" or bool(u["can_book"])

# ---------- accounts ----------
def register(name, email, password, role, department=""):
    if role not in ("Student","Lecturer"):
        raise PermissionError("Only Student or Lecturer accounts can be registered.")
    if not name.strip() or "@" not in email or not 8 <= len(password.encode()) <= 72:
        raise ValueError("Enter a name, a valid email and a password of 8 to 72 characters.")
    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
    try:
        with connect(True) as con:
            con.execute("INSERT INTO users(name,email,password_hash,role,department) VALUES(?,?,?,?,?)",
                        (name.strip(), email.strip().lower(), hashed, role, department))
    except sqlite3.IntegrityError:
        raise ValueError("That email is already registered.")

def login(email, password):
    found = rows("SELECT * FROM users WHERE email=?", (email.strip().lower(),))
    if found and len(password.encode()) <= 72 and bcrypt.checkpw(password.encode(), found[0]["password_hash"]):
        return require(found[0])

def update_profile(user, name, department, building):
    u = require(user)
    if not name.strip():
        raise ValueError("Name is required.")
    with connect(True) as con:
        con.execute("UPDATE users SET name=?,department=?,building=? WHERE user_id=?",
                    (name.strip(), department, building, u["user_id"]))

def list_users(user):
    require(user, "Administrator")
    return rows("SELECT user_id,name,email,role,can_book FROM users")

def set_user_access(user, target_id, role, allow_booking):
    admin = require(user, "Administrator")
    if target_id == admin["user_id"]:
        raise ValueError("You cannot change your own role.")
    with connect(True) as con:
        con.execute("UPDATE users SET role=?,can_book=? WHERE user_id=?", (role, int(allow_booking), target_id))
        log(con, admin["user_id"], "set_user_access", f"user {target_id}: {role}, can_book={allow_booking}")

# ---------- time slots ----------
def slots(active_only=True):
    return rows("SELECT * FROM time_slots WHERE is_active>=? ORDER BY start_time", (int(active_only),))

def save_slot(user, start, end, active=True):
    admin = require(user, "Administrator")
    start, end = (datetime.strptime(t, "%H:%M").strftime("%H:%M") for t in (start, end))
    if start >= end:
        raise ValueError("Start time must be before end time.")
    with connect(True) as con:
        con.execute("INSERT INTO time_slots(start_time,end_time,is_active) VALUES(?,?,?) "
                    "ON CONFLICT(start_time,end_time) DO UPDATE SET is_active=excluded.is_active",
                    (start, end, int(active)))
        log(con, admin["user_id"], "save_slot", f"{start}-{end} active={active}")

# ---------- classrooms ----------
def overlaps(con, room_id, day, start, end):
    return con.execute("SELECT 1 FROM bookings WHERE classroom_id=? AND booking_date=? AND booking_status='Confirmed' "
                       "AND start_time<? AND end_time>?", (room_id, day, end, start)).fetchone() is not None

def current_status(room):
    """Occupied and Reserved are worked out from bookings, not stored."""
    if room["status"] != "Available":
        return room["status"]
    t = now(); day, clock = t.date().isoformat(), t.strftime("%H:%M")
    found = rows("SELECT booking_date,start_time FROM bookings WHERE classroom_id=? AND booking_status='Confirmed' "
                 "AND (booking_date>? OR (booking_date=? AND end_time>?)) ORDER BY booking_date,start_time LIMIT 1",
                 (room["classroom_id"], day, day, clock))
    if not found:
        return "Available"
    live = found[0]["booking_date"] == day and found[0]["start_time"] <= clock
    return "Occupied" if live else "Reserved"

def search_classrooms(user, building, min_capacity=0, equipment=None, floor=None, room_number="",
                      status="", day="", start="", end=""):
    require(user)
    if not building:
        raise ValueError("Please tell me the building.")
    result = []
    for r in rows("SELECT * FROM classrooms WHERE lower(building)=lower(?) AND capacity>=? ORDER BY capacity",
                  (building.strip(), min_capacity or 0)):
        have = r["equipment"].lower()
        if floor is not None and r["floor"] != floor: continue
        if room_number and r["room_number"].lower() != room_number.lower(): continue
        if any(e.lower() not in have for e in equipment or []): continue
        r["current_status"] = current_status(r)
        if status and r["current_status"] != status: continue
        if day and start and end:
            date.fromisoformat(day)
            if not is_free(user, r["classroom_id"], day, start, end): continue
        result.append(r)
    return result

def get_classroom_details(user, classroom_id):
    require(user)
    found = rows("SELECT * FROM classrooms WHERE classroom_id=?", (classroom_id,))
    if not found:
        raise ValueError("Classroom not found.")
    return {**found[0], "current_status": current_status(found[0])}

def _validate_time(value):
    return datetime.strptime(value, "%H:%M").strftime("%H:%M")

def is_free(user, classroom_id, day, start, end):
    date.fromisoformat(day)
    start, end = _validate_time(start), _validate_time(end)
    if start >= end:
        raise ValueError("Start time must be before end time.")
    room = get_classroom_details(user, classroom_id)
    if room["status"] in BLOCKED:
        return False
    t = now()
    if room["status"] == "Occupied" and day == t.date().isoformat() and start <= t.strftime("%H:%M") < end:
        return False
    with connect() as con:
        return not overlaps(con, classroom_id, day, start, end)

def save_classroom(user, room_number, building, floor, capacity, equipment, status, description=""):
    admin = require(user, "Administrator")
    if not room_number.strip() or not building.strip() or capacity < 1 or status not in STATUSES:
        raise ValueError("Room, building, positive capacity and valid status are required.")
    with connect(True) as con:
        con.execute("INSERT INTO classrooms(room_number,building,floor,capacity,equipment,status,description) "
            "VALUES(?,?,?,?,?,?,?) ON CONFLICT(building,room_number) DO UPDATE SET floor=excluded.floor,"
            "capacity=excluded.capacity,equipment=excluded.equipment,status=excluded.status,description=excluded.description",
            (room_number.strip(), building.strip(), floor, capacity, equipment, status, description))
        log(con, admin["user_id"], "save_classroom", f"{building} {room_number}: {status}")

# ---------- bookings ----------
def _check_availability(user, classroom_id, day, slot_id, students, equipment=None):
    """Every booking rule except booking permission and overlap race. Returns (room, slot)."""
    require(user)
    room = get_classroom_details(user, classroom_id)
    slot = next((s for s in slots() if s["slot_id"] == slot_id), None)
    if not slot:
        raise ValueError("Choose an active time slot.")
    if datetime.fromisoformat(f"{date.fromisoformat(day).isoformat()}T{slot['start_time']}") <= now():
        raise ValueError("That time is in the past.")
    if room["status"] in BLOCKED:
        raise ValueError(f"Room is under {room['status']}.")
    if not 0 < students <= room["capacity"]:
        raise ValueError(f"Student count must be 1 to {room['capacity']}.")
    if any(e.lower() not in room["equipment"].lower() for e in equipment or []):
        raise ValueError("Room lacks the required equipment.")
    if not is_free(user, classroom_id, day, slot["start_time"], slot["end_time"]):
        raise ValueError("Room is already booked or in use then.")
    return room, slot

def check_request(user, classroom_id, day, slot_id, students, equipment=None):
    """Every booking rule except the overlap test. Returns (room, slot)."""
    if not can_book(user):
        raise PermissionError("You do not have booking permission.")
    return _check_availability(user, classroom_id, day, slot_id, students, equipment)

def create_booking(user, classroom_id, day, slot_id, students, purpose, confirmed=False, equipment=None):
    if not confirmed:
        raise ValueError("Explicit confirmation is required.")
    if not purpose.strip():
        raise ValueError("Purpose is required.")
    _, slot = check_request(user, classroom_id, day, slot_id, students, equipment)
    with connect(True) as con:
        if overlaps(con, classroom_id, day, slot["start_time"], slot["end_time"]):
            raise ValueError("Someone just booked that slot.")
        bid = con.execute("INSERT INTO bookings(classroom_id,user_id,booking_date,start_time,end_time,purpose) "
            "VALUES(?,?,?,?,?,?)", (classroom_id, user["user_id"], day, slot["start_time"], slot["end_time"], purpose)).lastrowid
        log(con, user["user_id"], "create_booking", f"booking {bid}")
    return bid

def find_alternatives(user, classroom_id, day, slot_id, students, equipment=None):
    wanted = get_classroom_details(user, classroom_id)
    out = []
    for r in search_classrooms(user, wanted["building"], students, equipment):
        try:
            _check_availability(user, r["classroom_id"], day, slot_id, students, equipment)
            out.append(r)
        except ValueError:
            pass
    return out

def get_bookings(user):
    u = require(user)
    data = rows("SELECT b.*,c.building,c.room_number FROM bookings b JOIN classrooms c USING(classroom_id) "
                "WHERE ?='Administrator' OR b.user_id=? ORDER BY booking_date DESC,start_time", (u["role"], u["user_id"]))
    t = now().strftime("%Y-%m-%d %H:%M")
    for b in data:
        if b["booking_status"] == "Confirmed" and f"{b['booking_date']} {b['end_time']}" <= t:
            b["booking_status"] = "Completed"
    return data

def cancel_booking(user, booking_id):
    b = next((x for x in get_bookings(user) if x["booking_id"] == booking_id), None)
    if not b or b["booking_status"] != "Confirmed":
        raise PermissionError("That booking cannot be cancelled by you.")
    with connect(True) as con:
        con.execute("UPDATE bookings SET booking_status='Cancelled' WHERE booking_id=?", (booking_id,))
        log(con, user["user_id"], "cancel_booking", f"booking {booking_id}")

def activity(user):
    u = require(user)
    return rows("SELECT * FROM activity_logs WHERE ?='Administrator' OR user_id=? ORDER BY log_id DESC LIMIT 100",
                (u["role"], u["user_id"]))
