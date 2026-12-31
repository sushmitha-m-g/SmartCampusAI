"""Gemini chooses tools; this controller runs them. Booking needs a button click."""
import json, os
from google import genai
from google.genai import types
import services as s
from db import connect

S, I = {"type":"string"}, {"type":"integer"}
L = {"type":"array","items":S}
BOOK = {"classroom_id":I, "day":S, "slot_id":I, "students":I}

def tool(name, description, props, required):
    return types.FunctionDeclaration(name=name, description=description,
        parameters_json_schema={"type":"object","properties":props,"required":required})

TOOLS = [
 tool("search_classrooms","Search rooms in a building. day is YYYY-MM-DD, times HH:MM.",
      {"building":S,"min_capacity":I,"equipment":L,"floor":I,"room_number":S,"status":S,"day":S,"start":S,"end":S},["building"]),
 tool("check_classroom_availability","Is a room free? Use the integer classroom_id from search_classrooms (not the room number).",{"classroom_id":I,"day":S,"start":S,"end":S},["classroom_id","day","start","end"]),
 tool("check_overlapping","Does a confirmed booking overlap? Use classroom_id from search_classrooms (not the room number).",{"classroom_id":I,"day":S,"start":S,"end":S},["classroom_id","day","start","end"]),
 tool("get_classroom_details","Room information. Use classroom_id from search_classrooms (not the room number).",{"classroom_id":I},["classroom_id"]),
 tool("list_time_slots","Bookable time slots.",{},[]),
 tool("create_booking","Prepare a booking for the user to confirm with a button. Does NOT book.",
      {**BOOK,"purpose":S,"equipment":L},[*BOOK,"purpose"]),
 tool("cancel_booking","Prepare a booking cancellation for the user to confirm with a button. Does NOT cancel. Use booking_id from get_booking_details.",
      {"booking_id":I},["booking_id"]),
 tool("find_alternative_classrooms","Other suitable rooms in the same building. Use classroom_id from search_classrooms and slot_id from list_time_slots.",{**BOOK,"equipment":L},list(BOOK)),
 tool("get_booking_details","The user's bookings (all, for administrators).",{},[]),
]

def run_tool(user, name, a, state):
    if name == "search_classrooms": return s.search_classrooms(user, **a)
    if name == "check_classroom_availability": return {"available": s.is_free(user, **a)}
    if name == "check_overlapping":
        s.require(user)
        with connect() as con:
            return {"overlap": s.overlaps(con, a["classroom_id"], a["day"], a["start"], a["end"])}
    if name == "get_classroom_details": return s.get_classroom_details(user, **a)
    if name == "list_time_slots": return s.slots()
    if name == "find_alternative_classrooms": return s.find_alternatives(user, **a)
    if name == "get_booking_details": return s.get_bookings(user)
    if name == "create_booking":
        if not a.get("purpose","").strip(): raise ValueError("Ask for the purpose.")
        room, slot = s.check_request(user, a["classroom_id"], a["day"], a["slot_id"], a["students"], a.get("equipment"))
        state["pending"] = {**a, "action": "book", "label": f"{room['building']} {room['room_number']}, {a['day']}, "
                            f"{slot['start_time']}-{slot['end_time']}, {a['students']} students: {a['purpose']}"}
        return {"status":"waiting for the user to press Confirm", "details": state["pending"]["label"]}
    if name == "cancel_booking":
        bid = a["booking_id"]
        b = next((x for x in s.get_bookings(user) if x["booking_id"] == bid), None)
        if not b or b["booking_status"] != "Confirmed":
            raise PermissionError("That booking cannot be cancelled by you.")
        state["pending"] = {"action": "cancel", "booking_id": bid,
                            "label": f"Booking #{bid}: {b['building']} {b['room_number']}, {b['booking_date']}, "
                                     f"{b['start_time']}-{b['end_time']} ({b['purpose']})"}
        return {"status":"waiting for the user to press Confirm", "details": state["pending"]["label"]}
    raise ValueError("Unknown tool")

def history(user, limit=20):
    s.require(user)
    return s.rows("SELECT role,content FROM chat_messages WHERE user_id=? ORDER BY message_id DESC LIMIT ?",
                  (user["user_id"], limit))[::-1]

def save(user, role, text):
    with connect(True) as con:
        con.execute("INSERT INTO chat_messages(user_id,role,content) VALUES(?,?,?)", (user["user_id"], role, text))

def build_contents(rows, text):
    """Build valid alternating user/model turns for Gemini."""
    contents = []
    for m in rows:
        role = "user" if m["role"] == "user" else "model"
        content = (m["content"] or "").strip()
        if not content:
            continue
        if not contents and role != "user":
            continue
        if contents and contents[-1].role == role:
            contents[-1].parts.append(types.Part(text=content))
        else:
            contents.append(types.Content(role=role, parts=[types.Part(text=content)]))
    if contents and contents[-1].role == "user":
        contents[-1].parts.append(types.Part(text=text))
    else:
        contents.append(types.Content(role="user", parts=[types.Part(text=text)]))
    return contents

def ask(user, text, state):
    u = s.require(user)
    key = os.getenv("GEMINI_API_KEY")
    if not key: raise ValueError("Add GEMINI_API_KEY to your .env file.")
    state.pop("pending", None)
    contents = build_contents(history(u), text)
    prompt = (f"You are SmartCampus AI. Now: {s.now():%A %Y-%m-%d %H:%M}. User role: {u['role']}. "
        "Use tools for every fact; never invent rooms, IDs, time slots, or bookings. "
        "Always ask for the building if the user has not given it; never assume one. "
        "Never guess a classroom_id or slot_id from memory or previous messages: if an ID is not "
        "present in a tool result from the current turn, call search_classrooms (using the exact "
        "building and optional room_number) or list_time_slots first to look it up. "
        "Pass dates as YYYY-MM-DD and times in 24-hour HH:MM format. "
        "Ask for any other missing detail. Bookings use the listed time slots; one booking is one slot. "
        "If a room is unavailable, explain and offer alternatives, never swap silently. "
        "Never say a booking is made or cancelled: the user must press Confirm to finalize any booking or cancellation.")
    client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=30000))
    config = types.GenerateContentConfig(system_instruction=prompt, tools=[types.Tool(function_declarations=TOOLS)])
    answer = "I could not finish within the tool limit. Please make the request simpler."
    for _ in range(8):
        reply = client.models.generate_content(model=os.getenv("GEMINI_MODEL","gemini-3.1-flash-lite"),
                                               contents=contents, config=config)
        if not reply.function_calls:
            answer = reply.text or "No answer was returned. Please try again."
            break
        contents.append(reply.candidates[0].content)
        results = []
        for call in reply.function_calls:
            try: out = {"result": run_tool(u, call.name, dict(call.args or {}), state)}
            except (ValueError, TypeError, KeyError, PermissionError) as e: out = {"error": str(e)}
            with connect(True) as con:
                s.log(con, u["user_id"], f"tool:{call.name}", json.dumps(out, default=str)[:200])
            results.append(types.Part(function_response=types.FunctionResponse(id=call.id, name=call.name, response=out)))
        contents.append(types.Content(role="user", parts=results))
    save(u, "user", text); save(u, "model", answer)
    return answer
