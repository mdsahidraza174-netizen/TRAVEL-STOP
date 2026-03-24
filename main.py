"""
TravelStop – FastAPI Backend
Run: uvicorn main:app --host 0.0.0.0 --port 8080 --reload
"""
import sqlite3, hashlib, random
from typing import Optional

from fastapi import FastAPI, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from pydantic import BaseModel

# ─────────────────────────────────────────────
# APP SETUP
# ─────────────────────────────────────────────
app = FastAPI(title="TravelStop")

app.add_middleware(SessionMiddleware, secret_key="travelstop_secret_2024")
app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")

DB = "database.db"

# ─────────────────────────────────────────────
# DATABASE
# ─────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    db = get_db()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id       INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT    UNIQUE NOT NULL,
        email    TEXT    UNIQUE NOT NULL,
        password TEXT    NOT NULL,
        role     TEXT    DEFAULT 'user'
    );

    CREATE TABLE IF NOT EXISTS bus (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        bus_number  TEXT NOT NULL,
        source      TEXT NOT NULL,
        destination TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS stops (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        stop_name TEXT    NOT NULL,
        latitude  REAL    NOT NULL,
        longitude REAL    NOT NULL,
        bus_id    INTEGER REFERENCES bus(id)
    );

    CREATE TABLE IF NOT EXISTS places (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        name      TEXT NOT NULL,
        type      TEXT NOT NULL CHECK(type IN ('washroom','food','rest_stop')),
        latitude  REAL NOT NULL,
        longitude REAL NOT NULL,
        rating    REAL DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS contributions (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id    INTEGER REFERENCES users(id),
        place_id   INTEGER REFERENCES places(id),
        date_added TEXT DEFAULT (date('now'))
    );

    CREATE TABLE IF NOT EXISTS feedback (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id    INTEGER REFERENCES users(id),
        place_id   INTEGER REFERENCES places(id),
        comment    TEXT,
        rating     INTEGER,
        date_added TEXT DEFAULT (date('now'))
    );

    CREATE TABLE IF NOT EXISTS bookings (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id     INTEGER REFERENCES users(id),
        place_id    INTEGER,
        place_name  TEXT NOT NULL,
        place_type  TEXT NOT NULL,
        name        TEXT NOT NULL,
        phone       TEXT NOT NULL,
        aadhaar     TEXT,
        date        TEXT NOT NULL,
        time        TEXT NOT NULL,
        type_option TEXT NOT NULL,
        status      TEXT DEFAULT 'pending',
        date_added  TEXT DEFAULT (date('now'))
    );
    """)

    # ── Seed demo data ──────────────────────────────────────
    if db.execute("SELECT COUNT(*) FROM bus").fetchone()[0] == 0:
        db.execute("INSERT INTO bus (bus_number, source, destination) VALUES ('CG04AB1234','Raipur','Nagpur')")
        db.execute("INSERT INTO bus (bus_number, source, destination) VALUES ('CG04CD5678','Raipur','Mumbai')")

        stops_data = [
            ("Raipur Bus Stand",     21.2514, 81.6296, 1),
            ("Durg Bus Stand",       21.1906, 81.2846, 1),
            ("Rajnandgaon Stand",    20.9614, 81.0286, 1),
            ("Gondia Bus Stand",     21.4606, 80.1947, 1),
            ("Nagpur Central",       21.1458, 79.0882, 1),
            ("Raipur Bus Stand",     21.2514, 81.6296, 2),
            ("Dhamtari Stand",       20.7098, 81.5495, 2),
            ("Jagdalpur Stand",      19.0748, 82.0390, 2),
        ]
        db.executemany(
            "INSERT INTO stops (stop_name, latitude, longitude, bus_id) VALUES (?,?,?,?)",
            stops_data
        )

        places_data = [
            ("Raipur Clean Washroom",       "washroom",  21.2520, 81.6300, 4.2),
            ("Highway Dhaba Raipur",        "food",      21.2480, 81.6280, 4.5),
            ("Durg Rest Point",             "rest_stop", 21.1910, 81.2850, 3.8),
            ("Rajnandgaon Washroom",        "washroom",  20.9620, 81.0290, 3.5),
            ("Rajnandgaon Dhaba",           "food",      20.9600, 81.0270, 4.0),
            ("Highway Rest Area Gondia",    "rest_stop", 21.4600, 80.1950, 4.1),
            ("Gondia Washroom",             "washroom",  21.4610, 80.1960, 3.9),
            ("Nagpur Bus Stand Food Court", "food",      21.1460, 79.0885, 4.7),
            ("Nagpur Washroom",             "washroom",  21.1455, 79.0880, 4.0),
        ]
        db.executemany(
            "INSERT INTO places (name, type, latitude, longitude, rating) VALUES (?,?,?,?,?)",
            places_data
        )

        # Demo owner account
        owner_pw = hashlib.sha256("owner123".encode()).hexdigest()
        try:
            db.execute(
                "INSERT INTO users (username, email, password, role) VALUES (?,?,?,?)",
                ("owner", "owner@travelstop.com", owner_pw, "owner")
            )
        except Exception:
            pass

    db.commit()
    db.close()

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────
def hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()

def get_session_user(request: Request):
    return {
        "user_id":  request.session.get("user_id"),
        "username": request.session.get("username"),
        "role":     request.session.get("role", "user"),
    }

def require_login(request: Request):
    if not request.session.get("user_id"):
        return None
    return get_session_user(request)

# ─────────────────────────────────────────────
# PAGE ROUTES
# ─────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {
        "request": request,
        "user": request.session.get("username"),
        "role": request.session.get("role", "user"),
    })

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "error": None})

@app.post("/login", response_class=HTMLResponse)
async def login_post(
    request: Request,
    email: str = Form(...),
    password: str = Form(...)
):
    pw  = hash_pw(password.strip())
    db  = get_db()
    user = db.execute(
        "SELECT * FROM users WHERE email=? AND password=?", (email.strip(), pw)
    ).fetchone()
    db.close()
    if user:
        request.session["user_id"]  = user["id"]
        request.session["username"] = user["username"]
        request.session["role"]     = user["role"] if "role" in user.keys() else "user"
        return RedirectResponse("/", status_code=302)
    return templates.TemplateResponse("login.html", {
        "request": request, "error": "Invalid email or password."
    })

@app.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request, "error": None})

@app.post("/register", response_class=HTMLResponse)
async def register_post(
    request: Request,
    username: str = Form(...),
    email:    str = Form(...),
    password: str = Form(...)
):
    pw = hash_pw(password.strip())
    db = get_db()
    try:
        db.execute(
            "INSERT INTO users (username, email, password, role) VALUES (?,?,?,?)",
            (username.strip(), email.strip(), pw, "user")
        )
        db.commit()
        db.close()
        return RedirectResponse("/login", status_code=302)
    except sqlite3.IntegrityError:
        db.close()
        return templates.TemplateResponse("register.html", {
            "request": request, "error": "Username or email already exists."
        })

@app.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/", status_code=302)

@app.get("/map", response_class=HTMLResponse)
async def map_page(request: Request):
    return templates.TemplateResponse("map.html", {
        "request": request,
        "user": request.session.get("username"),
    })

@app.get("/contributions", response_class=HTMLResponse)
async def contributions_page(request: Request):
    if not request.session.get("user_id"):
        return RedirectResponse("/login", status_code=302)
    db = get_db()
    my = db.execute("""
        SELECT p.name, p.type, p.rating, c.date_added
        FROM contributions c JOIN places p ON c.place_id = p.id
        WHERE c.user_id = ?
    """, (request.session["user_id"],)).fetchall()
    db.close()
    return templates.TemplateResponse("contributions.html", {
        "request": request,
        "user": request.session.get("username"),
        "contributions": [dict(r) for r in my],
    })

@app.get("/bookings", response_class=HTMLResponse)
async def bookings_page(request: Request):
    if not request.session.get("user_id"):
        return RedirectResponse("/login", status_code=302)
    db = get_db()
    rows = db.execute(
        "SELECT * FROM bookings WHERE user_id=? ORDER BY id DESC",
        (request.session["user_id"],)
    ).fetchall()
    db.close()
    return templates.TemplateResponse("bookings.html", {
        "request": request,
        "user": request.session.get("username"),
        "bookings": [dict(r) for r in rows],
    })

@app.get("/owner", response_class=HTMLResponse)
async def owner_page(request: Request):
    if request.session.get("role") != "owner":
        return RedirectResponse("/login", status_code=302)
    db = get_db()
    rows = db.execute(
        "SELECT b.*, u.username FROM bookings b LEFT JOIN users u ON b.user_id=u.id ORDER BY b.id DESC"
    ).fetchall()
    db.close()
    return templates.TemplateResponse("owner.html", {
        "request": request,
        "user": request.session.get("username"),
        "bookings": [dict(r) for r in rows],
    })


@app.get("/owner/login", response_class=HTMLResponse)
async def owner_login_page(request: Request):
    # Already logged in as owner → go to panel
    if request.session.get("role") == "owner":
        return RedirectResponse("/owner", status_code=302)
    return templates.TemplateResponse("owner_login.html", {"request": request, "error": None})

@app.post("/owner/login", response_class=HTMLResponse)
async def owner_login_post(
    request: Request,
    email:    str = Form(...),
    password: str = Form(...)
):
    pw   = hash_pw(password.strip())
    db   = get_db()
    user = db.execute(
        "SELECT * FROM users WHERE email=? AND password=? AND role=?",
        (email.strip(), pw, "owner")
    ).fetchone()
    db.close()
    if user:
        request.session["user_id"]  = user["id"]
        request.session["username"] = user["username"]
        request.session["role"]     = "owner"
        return RedirectResponse("/owner", status_code=302)
    return templates.TemplateResponse("owner_login.html", {
        "request": request,
        "error": "Invalid credentials or not an owner account."
    })

# ─────────────────────────────────────────────
# EXISTING API ROUTES (unchanged logic)
# ─────────────────────────────────────────────
@app.get("/api/route-search")
async def api_route_search(request: Request):
    src = request.query_params.get("from", "").strip().lower()
    dst = request.query_params.get("to",   "").strip().lower()
    db  = get_db()
    bus = db.execute(
        "SELECT * FROM bus WHERE LOWER(source)=? AND LOWER(destination)=?", (src, dst)
    ).fetchone()
    if not bus:
        db.close()
        return JSONResponse({"error": "Route not found"}, status_code=404)
    stops = db.execute(
        "SELECT * FROM stops WHERE bus_id=? ORDER BY id", (bus["id"],)
    ).fetchall()
    stop_list = [dict(s) for s in stops]
    places = []
    for s in stop_list:
        nearby = db.execute("""
            SELECT * FROM places
            WHERE ABS(latitude - ?) < 0.1 AND ABS(longitude - ?) < 0.1
        """, (s["latitude"], s["longitude"])).fetchall()
        places += [dict(p) for p in nearby]
    seen = set(); unique_places = []
    for p in places:
        if p["id"] not in seen:
            seen.add(p["id"]); unique_places.append(p)
    db.close()
    return JSONResponse({"bus": dict(bus), "stops": stop_list, "places": unique_places})

@app.get("/api/bus-search")
async def api_bus_search(request: Request):
    num = request.query_params.get("bus_number", "").strip()
    db  = get_db()
    bus = db.execute("SELECT * FROM bus WHERE LOWER(bus_number)=?", (num.lower(),)).fetchone()
    if not bus:
        db.close()
        return JSONResponse({"error": "Bus not found"}, status_code=404)
    stops = db.execute("SELECT * FROM stops WHERE bus_id=?", (bus["id"],)).fetchall()
    db.close()
    return JSONResponse({"bus": dict(bus), "stops": [dict(s) for s in stops]})

@app.get("/api/stop-search")
async def api_stop_search(request: Request):
    name = request.query_params.get("stop", "").strip().lower()
    db   = get_db()
    stop = db.execute("SELECT * FROM stops WHERE LOWER(stop_name) LIKE ?", (f"%{name}%",)).fetchone()
    if not stop:
        db.close()
        return JSONResponse({"error": "Stop not found"}, status_code=404)
    places = db.execute("""
        SELECT * FROM places
        WHERE ABS(latitude - ?) < 0.05 AND ABS(longitude - ?) < 0.05
    """, (stop["latitude"], stop["longitude"])).fetchall()
    db.close()
    return JSONResponse({"stop": dict(stop), "places": [dict(p) for p in places]})

@app.get("/api/nearby")
async def api_nearby(request: Request):
    try:
        lat = float(request.query_params.get("lat"))
        lng = float(request.query_params.get("lng"))
    except (TypeError, ValueError):
        return JSONResponse({"error": "Invalid coordinates"}, status_code=400)
    db = get_db()
    places = db.execute("""
        SELECT * FROM places
        WHERE ABS(latitude - ?) < 0.05 AND ABS(longitude - ?) < 0.05
    """, (lat, lng)).fetchall()
    db.close()
    return JSONResponse({"places": [dict(p) for p in places]})

@app.post("/api/contribute")
async def api_contribute(request: Request):
    if not request.session.get("user_id"):
        return JSONResponse({"error": "Login required"}, status_code=401)
    data = await request.json()
    db   = get_db()
    cur  = db.execute(
        "INSERT INTO places (name, type, latitude, longitude, rating) VALUES (?,?,?,?,?)",
        (data["name"], data["type"], data["latitude"], data["longitude"], data.get("rating", 0))
    )
    place_id = cur.lastrowid
    db.execute(
        "INSERT INTO contributions (user_id, place_id) VALUES (?,?)",
        (request.session["user_id"], place_id)
    )
    db.commit(); db.close()
    return JSONResponse({"success": True, "place_id": place_id})

@app.post("/api/feedback")
async def api_feedback(request: Request):
    if not request.session.get("user_id"):
        return JSONResponse({"error": "Login required"}, status_code=401)
    data = await request.json()
    db   = get_db()
    db.execute(
        "INSERT INTO feedback (user_id, place_id, comment, rating) VALUES (?,?,?,?)",
        (request.session["user_id"], data["place_id"], data["comment"], data["rating"])
    )
    avg = db.execute(
        "SELECT AVG(rating) FROM feedback WHERE place_id=?", (data["place_id"],)
    ).fetchone()[0]
    db.execute("UPDATE places SET rating=? WHERE id=?", (round(avg, 1), data["place_id"]))
    db.commit(); db.close()
    return JSONResponse({"success": True})

# ─────────────────────────────────────────────
# NEW API ROUTES
# ─────────────────────────────────────────────

# PART 1 — Availability check (simulated)
@app.get("/api/availability")
async def api_availability(request: Request):
    place_id = request.query_params.get("place_id")
    # 80% chance available (demo simulation)
    available = random.random() < 0.8
    slots     = random.randint(2, 12) if available else 0
    return JSONResponse({
        "place_id":  place_id,
        "available": available,
        "slots":     slots,
        "message":   f"{slots} slots available" if available else "Fully booked right now",
    })

# PART 2 — Book
class BookingRequest(BaseModel):
    place_id:    Optional[int] = None
    place_name:  str
    place_type:  str
    name:        str
    phone:       str
    aadhaar:     Optional[str] = ""
    date:        str
    time:        str
    type_option: str

@app.post("/api/book")
async def api_book(request: Request, body: BookingRequest):
    if not request.session.get("user_id"):
        return JSONResponse({"error": "Login required"}, status_code=401)
    db = get_db()
    cur = db.execute("""
        INSERT INTO bookings
          (user_id, place_id, place_name, place_type, name, phone, aadhaar, date, time, type_option, status)
        VALUES (?,?,?,?,?,?,?,?,?,?,'pending')
    """, (
        request.session["user_id"],
        body.place_id,
        body.place_name,
        body.place_type,
        body.name,
        body.phone,
        body.aadhaar,
        body.date,
        body.time,
        body.type_option,
    ))
    booking_id = cur.lastrowid
    db.commit(); db.close()
    return JSONResponse({"success": True, "booking_id": booking_id, "status": "pending"})

# PART 4 — Owner: accept / reject booking
@app.post("/api/owner/accept/{booking_id}")
async def owner_accept(booking_id: int, request: Request):
    if request.session.get("role") != "owner":
        return JSONResponse({"error": "Forbidden"}, status_code=403)
    db = get_db()
    db.execute("UPDATE bookings SET status='confirmed' WHERE id=?", (booking_id,))
    db.commit(); db.close()
    return JSONResponse({"success": True, "status": "confirmed"})

@app.post("/api/owner/reject/{booking_id}")
async def owner_reject(booking_id: int, request: Request):
    if request.session.get("role") != "owner":
        return JSONResponse({"error": "Forbidden"}, status_code=403)
    db = get_db()
    db.execute("UPDATE bookings SET status='rejected' WHERE id=?", (booking_id,))
    db.commit(); db.close()
    return JSONResponse({"success": True, "status": "rejected"})

# PART 3 — Booking status check (for notification polling)
@app.get("/api/booking-status/{booking_id}")
async def booking_status(booking_id: int, request: Request):
    if not request.session.get("user_id"):
        return JSONResponse({"error": "Login required"}, status_code=401)
    db = get_db()
    row = db.execute("SELECT status FROM bookings WHERE id=? AND user_id=?",
                     (booking_id, request.session["user_id"])).fetchone()
    db.close()
    if not row:
        return JSONResponse({"error": "Not found"}, status_code=404)
    return JSONResponse({"booking_id": booking_id, "status": row["status"]})

# ─────────────────────────────────────────────
# STARTUP
# ─────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    init_db()