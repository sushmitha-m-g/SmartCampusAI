from datetime import timedelta
import pytest, services as s, agent

def tomorrow_plus(): return (s.now().date() + timedelta(days=2)).isoformat()

def test_student_cannot_book(users):
    with pytest.raises(PermissionError):
        s.create_booking(users["student"], 1, tomorrow_plus(), 1, 10, "x", confirmed=True)

def test_conflict_and_cancel(users):
    u, d = users["lecturer"], tomorrow_plus()
    bid = s.create_booking(u, 2, d, 1, 40, "Class", confirmed=True)
    with pytest.raises(ValueError):
        s.create_booking(u, 2, d, 1, 40, "Class", confirmed=True)
    assert 3 in [r["classroom_id"] for r in s.find_alternatives(u, 2, d, 1, 40)]
    s.cancel_booking(u, bid)
    assert s.create_booking(u, 2, d, 1, 40, "Again", confirmed=True)

def test_maintenance_and_building(users):
    with pytest.raises(ValueError):
        s.check_request(users["lecturer"], 4, tomorrow_plus(), 1, 10)
    with pytest.raises(ValueError):
        s.search_classrooms(users["lecturer"], "")

def test_agent_tool_does_not_book(users):
    state, before = {}, len(s.get_bookings(users["admin"]))
    agent.run_tool(users["lecturer"], "create_booking",
        {"classroom_id":1,"day":tomorrow_plus(),"slot_id":1,"students":10,"purpose":"Lab"}, state)
    assert state["pending"] and len(s.get_bookings(users["admin"])) == before

def test_admin_only(users):
    with pytest.raises(PermissionError):
        s.save_slot(users["lecturer"], "18:00", "19:00")

def test_build_contents_normalizes_turns():
    rows = [
        {"role": "model", "content": "Leading model note"},
        {"role": "user", "content": "Hi"},
        {"role": "model", "content": "Hello"},
        {"role": "model", "content": "Booking confirmed: old"},
        {"role": "user", "content": "   "},
    ]
    contents = agent.build_contents(rows, "Next question")
    assert [c.role for c in contents] == ["user", "model", "user"]
    assert [p.text for p in contents[1].parts] == ["Hello", "Booking confirmed: old"]
    assert [p.text for p in contents[2].parts] == ["Next question"]

def test_student_can_find_alternatives(users):
    alts = s.find_alternatives(users["student"], 2, tomorrow_plus(), 7, 50)
    assert 3 in [r["classroom_id"] for r in alts]

def test_is_free_validates_time_format(users):
    with pytest.raises(ValueError):
        s.is_free(users["student"], 2, tomorrow_plus(), "2pm", "3pm")
    with pytest.raises(ValueError):
        s.is_free(users["student"], 2, tomorrow_plus(), "15:00", "14:00")

def test_agent_cancel_tool_does_not_cancel(users):
    u, d = users["lecturer"], tomorrow_plus()
    bid = s.create_booking(u, 2, d, 1, 20, "Seminar", confirmed=True)
    state = {}
    agent.run_tool(u, "cancel_booking", {"booking_id": bid}, state)
    assert state["pending"]["action"] == "cancel"
    assert state["pending"]["booking_id"] == bid
    booking = next(b for b in s.get_bookings(u) if b["booking_id"] == bid)
    assert booking["booking_status"] == "Confirmed"
