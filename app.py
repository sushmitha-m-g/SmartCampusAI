from datetime import timedelta
import html
import streamlit as st
import db, services as s, agent

st.set_page_config(page_title="SmartCampus AI", page_icon="🏫", layout="wide")
db.init(seed=False)

def attempt(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs); return True
    except (ValueError, PermissionError) as e:
        st.error(str(e))

def table(data, empty="Nothing here yet."):
    if data:
        st.dataframe(data, hide_index=True)
    else:
        st.info(empty)

def buildings():
    return [r["building"] for r in s.rows("SELECT DISTINCT building FROM classrooms")]

def slot_name(x): return f"{x['start_time']} - {x['end_time']}"

def render_chat(messages):
    if not messages:
        st.info("Start a conversation below to search rooms, check availability, book, or cancel.")
        return
    bubbles = []
    for m in messages:
        is_user = m["role"] == "user"
        align = "flex-end" if is_user else "flex-start"
        bg = "#d9fdd3" if is_user else "#ffffff"
        radius = "12px 12px 2px 12px" if is_user else "12px 12px 12px 2px"
        sender = "You" if is_user else "SmartCampus AI"
        label_color = "#0b5e4b" if is_user else "#1f5f8b"
        body = html.escape(m["content"])
        bubbles.append(
            f'<div style="display:flex;justify-content:{align};margin:8px 0;">'
            f'<div style="max-width:75%;background:{bg};color:#111b21;padding:8px 12px;'
            f'border-radius:{radius};box-shadow:0 1px 2px rgba(0,0,0,0.12);line-height:1.45;'
            f'word-wrap:break-word;white-space:pre-wrap;">'
            f'<div style="font-size:0.75rem;font-weight:600;color:{label_color};margin-bottom:2px;">{sender}</div>'
            f'{body}'
            f'</div></div>'
        )
    st.html(
        '<div style="background:#efeae2;border-radius:12px;padding:12px 16px;'
        'max-height:60vh;overflow-y:auto;margin-bottom:12px;'
        'display:flex;flex-direction:column-reverse;">'
        '<div>'
        + "".join(bubbles)
        + '</div></div>'
    )

if "user" not in st.session_state:
    st.title("SmartCampus AI")
    t1, t2 = st.tabs(["Sign in", "Create account"])
    with t1.form("login"):
        email, pw = st.text_input("Email"), st.text_input("Password", type="password")
        if st.form_submit_button("Sign in"):
            user = s.login(email, pw)
            if user:
                st.session_state.user = user; st.rerun()
            st.error("Wrong email or password.")
    with t2.form("register"):
        n, e = st.text_input("Name"), st.text_input("Email")
        p = st.text_input("Password (8+ characters)", type="password")
        r = st.selectbox("Role", ["Student","Lecturer"]); d = st.text_input("Department")
        if st.form_submit_button("Create account") and attempt(s.register, n, e, p, r, d):
            st.success("Account created. You can sign in now.")
    st.stop()

user = s.require(st.session_state.user)
admin = user["role"] == "Administrator"
pages = ["Dashboard","AI Assistant","Classrooms","Bookings","Profile","Activity Log"]
if admin: pages.append("Administration")
st.sidebar.title("SmartCampus AI")
st.sidebar.write(f"{user['name']} ({user['role']})")
page = st.sidebar.radio("Go to", pages)
if st.sidebar.button("Sign out"):
    st.session_state.clear(); st.rerun()
st.title(page)

if page == "Dashboard":
    st.write(f"Welcome, {user['name']}.")
    rooms = s.rows("SELECT * FROM classrooms")
    states = [s.current_status(r) for r in rooms]
    cols = st.columns(len(s.STATUSES) + 1)
    cols[0].metric("Classrooms", len(rooms))
    for col, name in zip(cols[1:], s.STATUSES): col.metric(name, states.count(name))
    if s.can_book(user):
        mine = s.get_bookings(user)
        st.metric("Upcoming bookings", sum(b["booking_status"] == "Confirmed" for b in mine))
        st.subheader("Recent bookings"); table(mine[:5])

elif page == "Classrooms":
    a, b, c = st.columns(3)
    building = a.selectbox("Building (required)", buildings(), index=None)
    room = b.text_input("Search room number")
    capacity = c.number_input("Minimum capacity", 0, 1000)
    floor = a.number_input("Floor", value=None, step=1)
    status = b.selectbox("Status", [""] + s.STATUSES)
    equip = c.text_input("Equipment (comma separated)")
    day = a.date_input("Date", value=None)
    slot = b.selectbox("Time slot", s.slots(), format_func=slot_name, index=None)
    if not building:
        st.info("Choose a building to search.")
    else:
        when = dict(day=day.isoformat(), start=slot["start_time"], end=slot["end_time"]) if day and slot else {}
        table(s.search_classrooms(user, building, capacity, [x.strip() for x in equip.split(",") if x.strip()],
              None if floor is None else int(floor), room, status, **when), "No rooms match these filters.")

elif page == "Bookings":
    if not s.can_book(user):
        st.warning("Students cannot book unless an administrator allows it.")
    else:
        building = st.selectbox("Building", buildings(), index=None)
        if building:
            rooms = s.search_classrooms(user, building)
            room = st.selectbox("Room", rooms, format_func=lambda r: f"{r['room_number']} (seats {r['capacity']}, {r['status']})")
            day = st.date_input("Date", s.now().date() + timedelta(days=1), min_value=s.now().date())
            slot = st.selectbox("Time slot", s.slots(), format_func=slot_name)
            students = st.number_input("Students", 1, 1000, 30)
            purpose = st.text_input("Purpose")
            sure = st.checkbox("I confirm these booking details")
            if st.button("Book room", disabled=not (sure and slot)):
                args = (user, room["classroom_id"], day.isoformat(), slot["slot_id"], students)
                if attempt(s.create_booking, *args, purpose, confirmed=True):
                    st.success("Booking confirmed.")
                else:
                    st.write("Other suitable rooms:")
                    attempt(lambda: table(s.find_alternatives(*args), "No alternatives for that slot."))
        mine = s.get_bookings(user)
        st.subheader("Booking history"); table(mine)
        active = [b["booking_id"] for b in mine if b["booking_status"] == "Confirmed"]
        if active:
            bid = st.selectbox("Booking ID to cancel", active)
            if st.checkbox("Yes, cancel it") and st.button("Cancel booking") and attempt(s.cancel_booking, user, bid):
                st.rerun()

elif page == "AI Assistant":
    render_chat(agent.history(user, 50))
    pending = st.session_state.get("pending")
    if pending:
        action = pending.get("action", "book")
        if action == "cancel":
            st.warning("Confirm cancellation: " + pending["label"])
            yes, no = st.columns(2)
            if yes.button("Confirm cancellation"):
                if attempt(s.cancel_booking, user, pending["booking_id"]):
                    agent.save(user, "model", "Booking cancelled: " + pending["label"])
                    del st.session_state.pending; st.rerun()
            if no.button("Discard"):
                del st.session_state.pending; st.rerun()
        else:
            st.warning("Confirm booking: " + pending["label"])
            yes, no = st.columns(2)
            if yes.button("Confirm booking"):
                args = {k: v for k, v in pending.items() if k not in ("label", "action")}
                if attempt(s.create_booking, user, confirmed=True, **args):
                    agent.save(user, "model", "Booking confirmed: " + pending["label"])
                    del st.session_state.pending; st.rerun()
            if no.button("Discard"):
                del st.session_state.pending; st.rerun()
    text = st.chat_input("Ask about classrooms or bookings")
    if text:
        try:
            with st.spinner("Checking the records..."):
                agent.ask(user, text, st.session_state)
            st.rerun()
        except Exception as e:
            st.error(f"The assistant could not respond: {e}")

elif page == "Profile":
    st.write(f"User ID: {user['user_id']}  |  Email: {user['email']}  |  Role: {user['role']}")
    with st.form("profile"):
        n = st.text_input("Name", user["name"]); d = st.text_input("Department", user["department"])
        b = st.text_input("Assigned building", user["building"])
        if st.form_submit_button("Save profile") and attempt(s.update_profile, user, n, d, b): st.rerun()

elif page == "Activity Log":
    table(s.activity(user))

elif page == "Administration" and admin:
    t1, t2, t3 = st.tabs(["Classrooms","Time slots","Users"])
    with t1:
        table(s.rows("SELECT * FROM classrooms"))
        with st.form("room"):
            st.write("Add a room, or enter an existing building and number to update it.")
            number, b = st.text_input("Room number"), st.text_input("Building")
            f = st.number_input("Floor", value=1); cap = st.number_input("Capacity", 1, 1000, 40)
            eq = st.text_input("Equipment"); status = st.selectbox("Status", s.STATUSES)
            desc = st.text_input("Description")
            if st.form_submit_button("Save room") and attempt(s.save_classroom, user, number, b, f, cap, eq, status, desc):
                st.success("Room saved. To retire a room, set it to Out of Service.")
    with t2:
        table(s.slots(False))
        with st.form("slot"):
            start, end = st.text_input("Start (HH:MM)"), st.text_input("End (HH:MM)")
            on = st.checkbox("Active", True)
            if st.form_submit_button("Save slot") and attempt(s.save_slot, user, start, end, on):
                st.success("Time slot saved.")
    with t3:
        people = s.list_users(user); table(people)
        with st.form("access"):
            who = st.selectbox("User", people, format_func=lambda p: p["email"])
            role = st.selectbox("New role", ["Student","Lecturer","Administrator"])
            allow = st.checkbox("Allow booking (students)")
            if st.form_submit_button("Save access") and attempt(s.set_user_access, user, who["user_id"], role, allow):
                st.success("Access updated.")
