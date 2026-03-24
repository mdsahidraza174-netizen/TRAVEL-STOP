# TravelStop – Setup Guide

## Requirements
- Python 3.8+
- Flask

## Installation

```bash
# 1. Project folder me jao
cd travelstop

# 2. Flask install karo
pip install flask

# 3. App run karo
python app.py
```

## Browser me open karo
```
http://localhost:5000
```

---

## Demo Data (Pre-loaded)

### Bus Routes
| Bus Number  | Source | Destination |
|-------------|--------|-------------|
| CG04AB1234  | Raipur | Nagpur      |
| CG04CD5678  | Raipur | Mumbai      |

### Test Searches
- **Route Search:** From: `raipur` → To: `nagpur`
- **Bus Search:** `CG04AB1234`
- **Stop Search:** `Raipur` or `Durg`

---

## Project Structure

```
travelstop/
├── app.py              ← Flask backend + all routes
├── database.db         ← SQLite (auto-created on first run)
├── requirements.txt
├── templates/
│   ├── index.html      ← Landing page + search
│   ├── login.html
│   ├── register.html
│   └── contributions.html
└── static/
    ├── style.css       ← Full UI stylesheet
    └── script.js       ← Map + search logic (Leaflet.js)
```

---

## API Endpoints

| Method | Endpoint             | Description               |
|--------|----------------------|---------------------------|
| GET    | `/api/route-search`  | `?from=Raipur&to=Nagpur`  |
| GET    | `/api/bus-search`    | `?bus_number=CG04AB1234`  |
| GET    | `/api/stop-search`   | `?stop=Bhilai`            |
| GET    | `/api/nearby`        | `?lat=21.25&lng=81.63`    |
| POST   | `/api/contribute`    | JSON body (login required)|
| POST   | `/api/feedback`      | JSON body (login required)|

---

## Teacher Explanation

**TravelStop** is a travel assistance web platform for bus passengers.

- **Backend:** Python Flask + SQLite
- **Frontend:** HTML5, CSS3, Vanilla JavaScript
- **Map:** Leaflet.js with OpenStreetMap tiles
- **Auth:** Session-based with SHA-256 password hashing
- **Database:** 6 tables — users, bus, stops, places, contributions, feedback

The platform helps passengers find clean washrooms, food points, and rest areas along any bus route. Users can contribute new locations on a map and rate existing ones.
"# TRAVELSTOP" 
