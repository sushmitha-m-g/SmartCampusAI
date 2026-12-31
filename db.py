"""Database connection, tables and sample data. Run: python db.py"""
import os, secrets, sqlite3
from contextlib import contextmanager
import bcrypt
from dotenv import load_dotenv

load_dotenv()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(user_id INTEGER PRIMARY KEY, name TEXT NOT NULL,
 email TEXT NOT NULL UNIQUE, password_hash BLOB NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('Student','Lecturer','Administrator')),
 department TEXT DEFAULT '', building TEXT DEFAULT '', can_book INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS classrooms(classroom_id INTEGER PRIMARY KEY, room_number TEXT NOT NULL,
 building TEXT NOT NULL, floor INTEGER NOT NULL, capacity INTEGER NOT NULL CHECK(capacity>0),
 equipment TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'Available'
 CHECK(status IN ('Available','Reserved','Occupied','Maintenance','Out of Service')),
 description TEXT DEFAULT '', UNIQUE(building, room_number));
CREATE TABLE IF NOT EXISTS time_slots(slot_id INTEGER PRIMARY KEY, start_time TEXT NOT NULL,
 end_time TEXT NOT NULL, is_active INTEGER DEFAULT 1, UNIQUE(start_time,end_time),
 CHECK(start_time<end_time));
CREATE TABLE IF NOT EXISTS bookings(booking_id INTEGER PRIMARY KEY,
 classroom_id INTEGER NOT NULL REFERENCES classrooms, user_id INTEGER NOT NULL REFERENCES users,
 booking_date TEXT NOT NULL, start_time TEXT NOT NULL, end_time TEXT NOT NULL,
 purpose TEXT NOT NULL, booking_status TEXT NOT NULL DEFAULT 'Confirmed'
 CHECK(booking_status IN ('Pending','Confirmed','Cancelled','Completed','Rejected')),
 created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS ix_book ON bookings(classroom_id, booking_date);
CREATE TABLE IF NOT EXISTS activity_logs(log_id INTEGER PRIMARY KEY, user_id INTEGER,
 action TEXT, details TEXT, timestamp TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS chat_messages(message_id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL,
 role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
"""

@contextmanager
def connect(write=False):
    con = sqlite3.connect(os.getenv("DATABASE_PATH", "smartcampus.db"), timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    try:
        # IMMEDIATE locks out other writers, so check-then-insert is safe
        con.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def init(seed=True):
    with connect() as con:
        for statement in SCHEMA.split(";"):
            if statement.strip():
                con.execute(statement)
    if not seed:
        return
    with connect(True) as con:
        if con.execute("SELECT 1 FROM users").fetchone():
            return print("Database already set up.")
        password = os.getenv("SEED_PASSWORD") or secrets.token_urlsafe(9)
        hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
        for role, name in [("Administrator","admin"),("Lecturer","lecturer"),("Student","student")]:
            con.execute("INSERT INTO users(name,email,password_hash,role,department) VALUES(?,?,?,?,?)",
                        (f"Sample {role}", f"{name}@campus.edu", hashed, role, "Computer Science"))
        con.executemany("INSERT INTO classrooms(room_number,building,floor,capacity,equipment,status) VALUES(?,?,?,?,?,?)",
            [("101","Main Building",1,40,"Whiteboard,Wi-Fi","Available"),
             ("204","Main Building",2,60,"Projector,Wi-Fi","Available"),
             ("301","Main Building",3,80,"Projector,Smartboard,Speakers","Available"),
             ("302","Main Building",3,70,"Projector","Maintenance"),
             ("L1","Science Block",1,30,"Computer systems,Air conditioning","Available")])
        con.executemany("INSERT INTO time_slots(start_time,end_time) VALUES(?,?)",
            [(f"{h:02}:00", f"{h+1:02}:00") for h in range(8, 18)])
        con.execute("INSERT INTO bookings(classroom_id,user_id,booking_date,start_time,end_time,purpose) "
                    "VALUES(3,2,date('now','+1 day'),'10:00','11:00','Sample lecture')")
    print("Sample logins: admin@ / lecturer@ / student@campus.edu")
    print("Password:", "the SEED_PASSWORD in .env" if os.getenv("SEED_PASSWORD") else password)

if __name__ == "__main__":
    init()
