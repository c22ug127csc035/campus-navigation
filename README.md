# Campus Shortest Path Navigation System

An interactive web-based pedestrian navigation system that helps students, faculty, and visitors find the shortest walking route between buildings on a college campus using **Python**, **Flask**, **SQLite**, **Graph Data Structures**, **Dijkstra's Algorithm**, **A\* Search**, and **Leaflet.js + OpenStreetMap**.

> **Demonstration Data Notice:** The pre-seeded campus locations and coordinates in `database/campus.db` are **clearly labeled demonstration data** modeling realistic walkable junctions and buildings for testing. Use the built-in **Admin Panel** or update `backend/database.py` to enter your own surveyed campus coordinates.

---

## 1. Project Abstract

Large university and college campuses contain dozens of academic blocks, libraries, dining halls, auditoriums, and pedestrian walkways. New students, parents, and campus visitors often struggle to locate buildings or identify the shortest accessible walking path—especially when pathways are temporarily closed for construction or contain stairs.

The **Campus Shortest Path Navigation System** models the campus pedestrian network as a **weighted graph** stored in an **SQLite** database, computes optimal walking routes in a **Flask REST API** using **Dijkstra's Shortest Path Algorithm** (and **A\*** search), and visualizes the highlighted route on an interactive **OpenStreetMap** map using **Leaflet.js**.

---

## 2. Problem Statement

- First-year students and visitors frequently get lost or take longer detours across large campuses.
- Generic map apps often lack internal pedestrian walkways, campus-specific building metadata, temporary walkway closures, or wheelchair-accessible path filtering.
- Static campus noticeboards or PDF maps cannot compute shortest distances, walking times, or step-by-step directions dynamically.

---

## 3. Objectives

1. Model campus buildings, entrances, and walkway junctions as a realistic weighted pedestrian graph.
2. Calculate the shortest walking route, total distance (in meters), and estimated walking time between any two campus locations.
3. Provide turn-by-turn compass walking directions and highlight the route on an interactive OpenStreetMap view.
4. Support advanced navigation needs: building search, A* heuristic search, closed-walkway avoidance, wheelchair-accessible routing, and alternative routes.
5. Include an Admin Dashboard to add, edit, or delete campus locations and open/close walking paths without modifying code.

---

## 4. Existing System vs. Proposed System

### Existing System
- Printed campus maps at the Main Gate or static PDF brochures.
- Relying on asking passersby for directions.
- No awareness of temporarily closed walkways, stairs vs. ramps, or exact walking distances.

### Proposed System
- Interactive web application accessible on both desktop and mobile browsers.
- Graph-based routing backed by SQLite so updates to buildings or closed walkways take effect immediately.
- Computes guaranteed shortest paths with Dijkstra's algorithm, plus A* search and alternative route comparison.
- Clear visual highlighting of start, destination, open paths, stairs, closed paths, and active route on OpenStreetMap.

---

## 5. System Architecture

The application follows a clean 3-tier architecture:

```
┌──────────────────────────────────────────────────────────┐
│  Frontend (Browser: HTML5, CSS3, JavaScript, Leaflet.js) │
│  - Navigation UI, Search, Admin Panel, OSM Map Tiles     │
└───────────────────────────┬──────────────────────────────┘
                            │ HTTP / JSON (REST API)
┌───────────────────────────▼──────────────────────────────┐
│  Backend (Python + Flask REST API + Graph Engine)        │
│  - backend/app.py    -> Input validation & API routes    │
│  - backend/graph.py  -> Weighted Graph, Dijkstra, A*     │
└───────────────────────────┬──────────────────────────────┘
                            │ SQLite3 Queries
┌───────────────────────────▼──────────────────────────────┐
│  Database (SQLite: database/campus.db)                   │
│  - locations, buildings, paths tables                    │
└──────────────────────────────────────────────────────────┘
```

### Folder Structure

```text
campus navigation/
├── backend/
│   ├── __init__.py
│   ├── app.py              # Flask REST API and static frontend server
│   ├── config.py           # Paths, walking speed (1.4 m/s), host/port config
│   ├── database.py         # SQLite schema, connection manager, seed & CRUD helpers
│   └── graph.py            # CampusGraph, Dijkstra, A*, alternative routes, directions
├── database/
│   └── campus.db           # SQLite database file (created automatically)
├── docs/
│   └── DEVELOPMENT_CHECKLIST.md
├── frontend/
│   ├── index.html          # Main responsive dashboard UI
│   ├── css/
│   │   └── style.css       # Desktop & mobile styling
│   └── js/
│       ├── app.js          # UI controls, search, API integration, Admin panel
│       └── map.js          # Leaflet.js & OpenStreetMap rendering
├── tests/
│   └── test_routing.py     # Automated unit & API integration tests
├── requirements.txt        # Python dependencies (Flask)
├── run.bat                 # Windows one-click startup script
└── README.md               # Complete project documentation
```

---

## 6. DSA Explanation

### Weighted Graph Representation
- **Vertices ($V$):** Campus buildings, entrances, and walkway junctions (`locations` table).
- **Edges ($E$):** Actual walkable pedestrian segments (`paths` table). No buildings are connected across imaginary straight lines through obstacles; paths route through walkway junctions.
- **Weights ($w$):** Walking distance in meters (computed using the Haversine geodesic formula along each walkway segment).
- **Storage:** Adjacency list (`Dict[int, List[Edge]]`), which uses $O(V + E)$ memory.

### Dijkstra's Shortest Path Algorithm
Dijkstra's algorithm finds the minimum-distance path from a starting vertex $s$ to a destination vertex $t$ in a graph with non-negative edge weights using a **min-heap priority queue** (`heapq`):
- **Time Complexity:** $O((V + E) \log V)$
- **Space Complexity:** $O(V + E)$

### A\* Search Algorithm (Advanced Feature)
A\* improves search efficiency by prioritizing vertices using $f(n) = g(n) + h(n)$:
- $g(n)$: Exact walking distance from start to vertex $n$.
- $h(n)$: Straight-line Haversine distance from vertex $n$ to the destination.
Because straight-line distance never exceeds actual walking distance, $h(n)$ is **admissible**, guaranteeing the exact same optimal shortest path as Dijkstra while exploring vertices directed toward the goal.

---

## 7. Algorithm Pseudocode

### Dijkstra's Algorithm

```text
function DIJKSTRA(Graph, start, destination):
    for each vertex v in Graph.vertices:
        dist[v] <- INFINITY
        prev_edge[v] <- NULL
    dist[start] <- 0
    visited <- empty set
    PQ <- min-heap containing (0, start)

    while PQ is not empty:
        (current_dist, u) <- POP_MIN(PQ)
        if u in visited:
            continue
        add u to visited

        if u == destination:
            break

        for each edge (u -> v, weight w) in Graph.adjacency[u]:
            if v not in visited and current_dist + w < dist[v]:
                dist[v] <- current_dist + w
                prev_edge[v] <- edge
                PUSH(PQ, (dist[v], v))

    if dist[destination] == INFINITY:
        return NO_ROUTE_FOUND

    return RECONSTRUCT_PATH(prev_edge, start, destination), dist[destination]
```

### A\* Search Algorithm

```text
function A_STAR(Graph, start, destination):
    for each vertex v in Graph.vertices:
        g[v] <- INFINITY
        prev_edge[v] <- NULL
    g[start] <- 0
    closed <- empty set
    PQ <- min-heap containing (HAVERSINE(start, destination), 0, start)

    while PQ is not empty:
        (f_score, current_g, u) <- POP_MIN(PQ)
        if u in closed:
            continue
        add u to closed

        if u == destination:
            break

        for each edge (u -> v, weight w) in Graph.adjacency[u]:
            if v not in closed:
                tentative_g <- current_g + w
                if tentative_g < g[v]:
                    g[v] <- tentative_g
                    prev_edge[v] <- edge
                    f <- tentative_g + HAVERSINE(v, destination)
                    PUSH(PQ, (f, tentative_g, v))

    if g[destination] == INFINITY:
        return NO_ROUTE_FOUND

    return RECONSTRUCT_PATH(prev_edge, start, destination), g[destination]
```

---

## 8. Database Design (SQLite)

### Table 1: `locations`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique location identifier |
| `name` | TEXT | NOT NULL UNIQUE | Building or junction name |
| `latitude` | REAL | NOT NULL | Latitude coordinate |
| `longitude` | REAL | NOT NULL | Longitude coordinate |
| `description` | TEXT | NOT NULL | Location overview |
| `node_type` | TEXT | `'building' \| 'entrance' \| 'junction'` | Node role in the graph |
| `is_demo` | INTEGER | DEFAULT 1 | Flag marking demo dataset |

### Table 2: `buildings`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique building record ID |
| `location_id` | INTEGER | UNIQUE, FK -> `locations(id)` | Linked campus location |
| `category` | TEXT | NOT NULL | e.g., Academic, Library, Dining |
| `floors` | INTEGER | DEFAULT 1 | Number of floors |
| `opening_hours` | TEXT | NOT NULL | Operating hours |
| `facilities` | TEXT | NOT NULL | Available campus amenities |
| `wheelchair_accessible` | INTEGER | DEFAULT 1 | 1 = accessible, 0 = restricted |

### Table 3: `paths`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique walking path ID |
| `start_location_id` | INTEGER | FK -> `locations(id)` | Starting vertex |
| `end_location_id` | INTEGER | FK -> `locations(id)` | Ending vertex |
| `distance_meters` | REAL | CHECK (> 0) | Walking distance in meters |
| `status` | TEXT | `'open' \| 'closed'` | Current walkway availability |
| `is_accessible` | INTEGER | DEFAULT 1 | 1 = paved/ramp, 0 = stairs |
| `path_name` | TEXT | NOT NULL | Human-readable walkway name |
| `is_bidirectional` | INTEGER | DEFAULT 1 | 1 = two-way, 0 = one-way |

---

## 9. API Documentation

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Health check returning service status |
| `GET` | `/api/locations` | List all locations (supports `?include_junctions=false&search=...`) |
| `GET` | `/api/locations/<id>` | Get details for a specific location |
| `POST` | `/api/locations` | Create a new location (Admin) |
| `PUT` | `/api/locations/<id>` | Update an existing location (Admin) |
| `DELETE` | `/api/locations/<id>` | Delete a location and cascading paths (Admin) |
| `GET` | `/api/paths` | List all walking path segments |
| `POST` | `/api/paths` | Create a new walking path (Admin) |
| `PUT` | `/api/paths/<id>` | Update walkway status, accessibility, or distance (Admin) |
| `DELETE` | `/api/paths/<id>` | Delete a walking path (Admin) |
| `POST` | `/api/route` | Compute shortest (and alternative) walking route |

### Example `POST /api/route` Request & Response

**Request:**
```json
{
  "start_id": 1,
  "end_id": 7,
  "algorithm": "dijkstra",
  "avoid_closed": true,
  "accessible_only": false,
  "include_alternative": true
}
```

**Success Response (`200 OK`):**
```json
{
  "found": true,
  "algorithm": "dijkstra",
  "total_distance_meters": 353.1,
  "estimated_time_seconds": 253,
  "estimated_time_minutes": 4.2,
  "node_ids": [1, 2, 4, 6, 7],
  "coordinates": [[12.97, 77.594], ...],
  "steps": [
    {
      "step_number": 1,
      "from_name": "Main Gate",
      "to_name": "South Plaza Junction",
      "path_name": "Main Entrance Boulevard",
      "distance_meters": 66.7,
      "compass_direction": "North",
      "instruction": "Start from Main Gate and head North along Main Entrance Boulevard toward South Plaza Junction."
    }
  ]
}
```

---

## 10. How to Run Locally on Windows

### Option A: One-Click Launcher
Double-click `run.bat` in the project folder, or run in PowerShell:
```powershell
.\run.bat
```

### Option B: Manual PowerShell Commands
```powershell
# 1. Activate the Python virtual environment
.\venv\Scripts\Activate.ps1

# 2. (Optional) Re-initialize SQLite database
python -m backend.database

# 3. Start the Flask server
python -m backend.app
```
Then open your web browser to **http://127.0.0.1:5000**.

---

## 11. Testing Report

Automated test suite: `tests/test_routing.py`  
Run command: `.\venv\Scripts\python.exe -m unittest tests\test_routing.py -v`

| Test Case | Scenario | Result |
| :--- | :--- | :---: |
| `test_1_main_gate_to_library` | Main Gate -> Library shortest path & A* parity | **PASS** |
| `test_2_main_gate_to_canteen` | Main Gate -> Canteen distance & time | **PASS** |
| `test_3_library_to_cse_department` | Library -> CSE Department & alternative route | **PASS** |
| `test_4_canteen_to_auditorium_and_accessible_option` | Canteen -> Auditorium & accessible ramp filter | **PASS** |
| `test_5_same_start_and_destination` | Same start & destination (0 m, 0 s) | **PASS** |
| `test_6_invalid_location_id` | Invalid/non-existent location IDs (400/404) | **PASS** |
| `test_7_no_available_route` | Isolated location `Old Observatory` (422 error) | **PASS** |
| `test_8_closed_walking_path_avoidance` | Avoid closed path & handle all-paths-closed | **PASS** |
| `test_9_frontend_and_admin_crud` | Static frontend assets & Admin CRUD lifecycle | **PASS** |
| `test_10_dijkstra_matches_exhaustive_shortest_path` | Cross-check Dijkstra vs exhaustive path search | **PASS** |

**Summary:** 10 / 10 automated tests passed in 0.727s with zero warnings or errors.

---

## 12. Future Enhancements

- Indoor floor-plan routing inside multi-story buildings (stairs, elevators, room numbers).
- Live GPS user location tracking ("Navigate from my current position") on mobile devices.
- QR code signposts around campus that open pre-filled starting locations in the browser.
- User-submitted walkway obstruction reports (rainwater logging, construction alerts).
- Multi-stop tour mode for campus orientation visits.

