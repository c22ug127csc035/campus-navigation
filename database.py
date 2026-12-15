"""SQLite database initialization, schema setup, and CRUD helpers."""

from contextlib import contextmanager
import math
import os
import sqlite3
from typing import Any, Dict, Iterator, List, Optional

from backend.config import DATABASE_DIR, DATABASE_PATH


def get_connection(db_path: str = DATABASE_PATH) -> sqlite3.Connection:
    """Open an SQLite connection with row dictionary access and foreign keys enabled."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def open_db(db_path: str = DATABASE_PATH) -> Iterator[sqlite3.Connection]:
    """Context manager that commits/rolls back and always closes the SQLite connection."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute straight-line geodesic distance in meters between two GPS coordinates."""
    earth_radius_m = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(earth_radius_m * c, 1)


def init_db(db_path: str = DATABASE_PATH, seed_demo: bool = True) -> None:
    """Create database tables if missing and optionally seed demonstration campus data."""
    os.makedirs(DATABASE_DIR, exist_ok=True)
    with open_db(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                description TEXT NOT NULL,
                node_type TEXT NOT NULL DEFAULT 'building'
                    CHECK (node_type IN ('building', 'entrance', 'junction')),
                is_demo INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS buildings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location_id INTEGER NOT NULL UNIQUE,
                category TEXT NOT NULL DEFAULT 'Academic',
                floors INTEGER NOT NULL DEFAULT 1,
                opening_hours TEXT NOT NULL DEFAULT '08:00 AM - 06:00 PM',
                facilities TEXT NOT NULL DEFAULT 'Standard campus facilities',
                wheelchair_accessible INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (location_id) REFERENCES locations(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS paths (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_location_id INTEGER NOT NULL,
                end_location_id INTEGER NOT NULL,
                distance_meters REAL NOT NULL CHECK (distance_meters > 0),
                status TEXT NOT NULL DEFAULT 'open'
                    CHECK (status IN ('open', 'closed')),
                is_accessible INTEGER NOT NULL DEFAULT 1,
                path_name TEXT NOT NULL DEFAULT 'Campus Walkway',
                is_bidirectional INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (start_location_id) REFERENCES locations(id) ON DELETE CASCADE,
                FOREIGN KEY (end_location_id) REFERENCES locations(id) ON DELETE CASCADE
            );
            """
        )

        if seed_demo:
            count = conn.execute("SELECT COUNT(*) FROM locations").fetchone()[0]
            if count == 0:
                _seed_demonstration_data(conn)


def _seed_demonstration_data(conn: sqlite3.Connection) -> None:
    """Populate clearly labeled demonstration campus coordinates and walkable edges."""
    # NOTE: Demonstration coordinates only (not surveyed for a specific real college).
    # Modeled on a clean campus grid with junction nodes so paths follow walkways.
    demo_locations = [
        # (name, lat, lon, description, node_type, category, floors, hours, facilities, accessible)
        (
            "Main Gate",
            12.97000,
            77.59400,
            "[DEMO DATA] Primary campus pedestrian entrance and security checkpoint.",
            "entrance",
            "Entrance",
            1,
            "24 Hours",
            "Security Desk, Visitor Pass Counter, Campus Map Board",
            1,
        ),
        (
            "South Plaza Junction",
            12.97060,
            77.59400,
            "[DEMO DATA] Main paved walkway junction north of the Main Gate.",
            "junction",
            "Junction",
            1,
            "24 Hours",
            "Paved Walkway Intersection, Directional Signage",
            1,
        ),
        (
            "Admin Block",
            12.97060,
            77.59310,
            "[DEMO DATA] Administrative offices, admissions, and student helpdesk.",
            "building",
            "Administration",
            3,
            "09:00 AM - 05:00 PM",
            "Admissions Office, Accounts, Ramp Access, Elevators",
            1,
        ),
        (
            "Central Junction",
            12.97140,
            77.59400,
            "[DEMO DATA] Central campus roundabout connecting West, East, and North quads.",
            "junction",
            "Junction",
            1,
            "24 Hours",
            "Shaded Seating, Campus Clock Tower, Paved Paths",
            1,
        ),
        (
            "Library",
            12.97140,
            77.59300,
            "[DEMO DATA] Central Academic Library with reading halls and digital archives.",
            "building",
            "Library",
            4,
            "08:00 AM - 10:00 PM",
            "Reading Rooms, Wi-Fi, Computer Lab, Elevator, Ramp",
            1,
        ),
        (
            "Academic Square Junction",
            12.97220,
            77.59400,
            "[DEMO DATA] Northern academic plaza junction leading to engineering blocks.",
            "junction",
            "Junction",
            1,
            "24 Hours",
            "Covered Pergola, Drinking Water Station",
            1,
        ),
        (
            "CSE Department",
            12.97220,
            77.59300,
            "[DEMO DATA] Computer Science & Engineering classrooms, labs, and faculty cabins.",
            "building",
            "Academic",
            4,
            "08:30 AM - 07:00 PM",
            "Coding Labs, Seminar Hall, High-Speed Wi-Fi, Elevator",
            1,
        ),
        (
            "East Walkway Junction",
            12.97140,
            77.59510,
            "[DEMO DATA] Eastern promenade junction between Canteen and Auditorium path.",
            "junction",
            "Junction",
            1,
            "24 Hours",
            "Paved Sidewalk, Street Lighting",
            1,
        ),
        (
            "Canteen",
            12.97070,
            77.59510,
            "[DEMO DATA] Student food court and coffee corner.",
            "building",
            "Dining",
            2,
            "07:30 AM - 09:00 PM",
            "Cafeteria Seating, Bakery, Ground-Floor Ramp Access",
            1,
        ),
        (
            "North East Junction",
            12.97220,
            77.59510,
            "[DEMO DATA] Walkway junction connecting Auditorium and Sports Complex.",
            "junction",
            "Junction",
            1,
            "24 Hours",
            "Paved Walkway, Benches",
            1,
        ),
        (
            "Auditorium",
            12.97220,
            77.59600,
            "[DEMO DATA] Main campus auditorium for seminars, conferences, and cultural events.",
            "building",
            "Events",
            2,
            "08:00 AM - 09:00 PM",
            "800-Seat Hall, Audio/Visual Booth, Accessible Entrance",
            1,
        ),
        (
            "Physics & Labs Block",
            12.97290,
            77.59400,
            "[DEMO DATA] Applied Sciences laboratories and lecture rooms.",
            "building",
            "Academic",
            3,
            "08:30 AM - 06:00 PM",
            "Optics Lab, Electronics Lab, Wheelchair Ramp",
            1,
        ),
        (
            "Sports Complex",
            12.97290,
            77.59510,
            "[DEMO DATA] Indoor stadium, gymnasium, and outdoor track entrance.",
            "building",
            "Sports",
            2,
            "06:00 AM - 08:30 PM",
            "Basketball Court, Gym, Locker Rooms, First Aid",
            1,
        ),
        (
            "Old Observatory",
            12.97350,
            77.59610,
            "[DEMO DATA] Historic hillside annex currently unreachable due to construction.",
            "building",
            "Restricted",
            1,
            "Temporarily Closed",
            "Under Renovation (No Active Pedestrian Path)",
            0,
        ),
    ]

    name_to_id: Dict[str, int] = {}
    coords: Dict[str, tuple] = {}

    for (
        name,
        lat,
        lon,
        desc,
        node_type,
        category,
        floors,
        hours,
        facilities,
        accessible,
    ) in demo_locations:
        cur = conn.execute(
            """
            INSERT INTO locations (name, latitude, longitude, description, node_type, is_demo)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (name, lat, lon, desc, node_type),
        )
        loc_id = cur.lastrowid
        name_to_id[name] = loc_id
        coords[name] = (lat, lon)

        if node_type != "junction":
            conn.execute(
                """
                INSERT INTO buildings (
                    location_id, category, floors, opening_hours, facilities, wheelchair_accessible
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (loc_id, category, floors, hours, facilities, accessible),
            )

    # Walkable pedestrian connections (start_name, end_name, status, is_accessible, path_name)
    # Distances are computed directly from node coordinates along each walkway segment.
    demo_edges = [
        ("Main Gate", "South Plaza Junction", "open", 1, "Main Entrance Boulevard"),
        ("South Plaza Junction", "Admin Block", "open", 1, "Admin Wing Walkway"),
        ("South Plaza Junction", "Central Junction", "open", 1, "Central Avenue South"),
        ("South Plaza Junction", "Canteen", "open", 1, "South Dining Promenade"),
        ("Central Junction", "Library", "open", 1, "Library Front Walkway"),
        ("Central Junction", "Academic Square Junction", "open", 1, "Central Avenue North"),
        ("Central Junction", "East Walkway Junction", "open", 1, "East-West Central Path"),
        ("Library", "CSE Department", "open", 1, "West Academic Corridor"),
        ("Academic Square Junction", "CSE Department", "open", 1, "CSE Plaza Path"),
        ("Academic Square Junction", "North East Junction", "open", 1, "North Quad Walkway"),
        ("Academic Square Junction", "Physics & Labs Block", "open", 1, "Science Walk"),
        ("East Walkway Junction", "North East Junction", "open", 1, "Eastern Promenade"),
        ("North East Junction", "Auditorium", "open", 1, "Auditorium Approach"),
        ("North East Junction", "Sports Complex", "open", 1, "Sports Avenue"),
        ("Physics & Labs Block", "Sports Complex", "open", 1, "North Perimeter Path"),
        # Steep stone steps between Canteen and East Walkway Junction (non-accessible shortcut)
        ("Canteen", "East Walkway Junction", "open", 0, "Canteen Stone Steps"),
        # Closed courtyard path under maintenance (must be avoided by default)
        ("Admin Block", "Library", "closed", 1, "West Courtyard Path (Closed)"),
    ]

    for start_name, end_name, status, is_accessible, path_name in demo_edges:
        lat1, lon1 = coords[start_name]
        lat2, lon2 = coords[end_name]
        dist = haversine_meters(lat1, lon1, lat2, lon2)
        conn.execute(
            """
            INSERT INTO paths (
                start_location_id, end_location_id, distance_meters,
                status, is_accessible, path_name, is_bidirectional
            )
            VALUES (?, ?, ?, ?, ?, ?, 1)
            """,
            (name_to_id[start_name], name_to_id[end_name], dist, status, is_accessible, path_name),
        )


def fetch_all_locations(
    include_junctions: bool = True,
    db_path: str = DATABASE_PATH,
) -> List[Dict[str, Any]]:
    """Return all campus locations joined with optional building details."""
    query = """
        SELECT
            l.id,
            l.name,
            l.latitude,
            l.longitude,
            l.description,
            l.node_type,
            l.is_demo,
            b.category,
            b.floors,
            b.opening_hours,
            b.facilities,
            b.wheelchair_accessible
        FROM locations l
        LEFT JOIN buildings b ON b.location_id = l.id
    """
    if not include_junctions:
        query += " WHERE l.node_type != 'junction'"
    query += " ORDER BY l.id ASC"

    with open_db(db_path) as conn:
        rows = conn.execute(query).fetchall()
    return [dict(row) for row in rows]


def fetch_location_by_id(
    location_id: int,
    db_path: str = DATABASE_PATH,
) -> Optional[Dict[str, Any]]:
    """Return a single location and its building metadata by ID, or None."""
    with open_db(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                l.id,
                l.name,
                l.latitude,
                l.longitude,
                l.description,
                l.node_type,
                l.is_demo,
                b.category,
                b.floors,
                b.opening_hours,
                b.facilities,
                b.wheelchair_accessible
            FROM locations l
            LEFT JOIN buildings b ON b.location_id = l.id
            WHERE l.id = ?
            """,
            (location_id,),
        ).fetchone()
    return dict(row) if row else None


def fetch_all_paths(db_path: str = DATABASE_PATH) -> List[Dict[str, Any]]:
    """Return all walking paths with start and end location names."""
    with open_db(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                p.id,
                p.start_location_id,
                s.name AS start_name,
                p.end_location_id,
                e.name AS end_name,
                p.distance_meters,
                p.status,
                p.is_accessible,
                p.path_name,
                p.is_bidirectional
            FROM paths p
            JOIN locations s ON s.id = p.start_location_id
            JOIN locations e ON e.id = p.end_location_id
            ORDER BY p.id ASC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def create_location(data: Dict[str, Any], db_path: str = DATABASE_PATH) -> Dict[str, Any]:
    """Insert a new campus location (and building record when applicable)."""
    node_type = data.get("node_type", "building")
    with open_db(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO locations (name, latitude, longitude, description, node_type, is_demo)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                data["name"].strip(),
                float(data["latitude"]),
                float(data["longitude"]),
                data["description"].strip(),
                node_type,
                int(data.get("is_demo", 0)),
            ),
        )
        loc_id = cur.lastrowid

        if node_type != "junction":
            conn.execute(
                """
                INSERT INTO buildings (
                    location_id, category, floors, opening_hours, facilities, wheelchair_accessible
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    loc_id,
                    data.get("category", "Academic"),
                    int(data.get("floors", 1)),
                    data.get("opening_hours", "08:00 AM - 06:00 PM"),
                    data.get("facilities", "Standard campus facilities"),
                    int(data.get("wheelchair_accessible", 1)),
                ),
            )
    created = fetch_location_by_id(loc_id, db_path=db_path)
    assert created is not None
    return created


def update_location(
    location_id: int,
    data: Dict[str, Any],
    db_path: str = DATABASE_PATH,
) -> Optional[Dict[str, Any]]:
    """Update an existing campus location and optional building metadata."""
    existing = fetch_location_by_id(location_id, db_path=db_path)
    if not existing:
        return None

    name = str(data.get("name", existing["name"])).strip()
    latitude = float(data.get("latitude", existing["latitude"]))
    longitude = float(data.get("longitude", existing["longitude"]))
    description = str(data.get("description", existing["description"])).strip()
    node_type = data.get("node_type", existing["node_type"])

    with open_db(db_path) as conn:
        conn.execute(
            """
            UPDATE locations
            SET name = ?, latitude = ?, longitude = ?, description = ?, node_type = ?
            WHERE id = ?
            """,
            (name, latitude, longitude, description, node_type, location_id),
        )

        if node_type != "junction":
            has_building = conn.execute(
                "SELECT id FROM buildings WHERE location_id = ?", (location_id,)
            ).fetchone()
            category = data.get("category", existing.get("category") or "Academic")
            floors = int(data.get("floors", existing.get("floors") or 1))
            hours = data.get("opening_hours", existing.get("opening_hours") or "08:00 AM - 06:00 PM")
            facilities = data.get("facilities", existing.get("facilities") or "Standard campus facilities")
            accessible = int(data.get("wheelchair_accessible", existing.get("wheelchair_accessible") if existing.get("wheelchair_accessible") is not None else 1))

            if has_building:
                conn.execute(
                    """
                    UPDATE buildings
                    SET category = ?, floors = ?, opening_hours = ?, facilities = ?, wheelchair_accessible = ?
                    WHERE location_id = ?
                    """,
                    (category, floors, hours, facilities, accessible, location_id),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO buildings (
                        location_id, category, floors, opening_hours, facilities, wheelchair_accessible
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (location_id, category, floors, hours, facilities, accessible),
                )
    return fetch_location_by_id(location_id, db_path=db_path)


def delete_location(location_id: int, db_path: str = DATABASE_PATH) -> bool:
    """Delete a location (and cascading paths/building metadata). Returns True if deleted."""
    with open_db(db_path) as conn:
        cur = conn.execute("DELETE FROM locations WHERE id = ?", (location_id,))
        return cur.rowcount > 0


def create_path(data: Dict[str, Any], db_path: str = DATABASE_PATH) -> Dict[str, Any]:
    """Insert a new walking path between two existing locations."""
    start_id = int(data["start_location_id"])
    end_id = int(data["end_location_id"])
    distance = float(data["distance_meters"])
    status = data.get("status", "open")
    is_accessible = int(data.get("is_accessible", 1))
    path_name = str(data.get("path_name", "Campus Walkway")).strip() or "Campus Walkway"
    is_bidirectional = int(data.get("is_bidirectional", 1))

    with open_db(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO paths (
                start_location_id, end_location_id, distance_meters,
                status, is_accessible, path_name, is_bidirectional
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (start_id, end_id, distance, status, is_accessible, path_name, is_bidirectional),
        )
        path_id = cur.lastrowid
        row = conn.execute(
            """
            SELECT
                p.id,
                p.start_location_id,
                s.name AS start_name,
                p.end_location_id,
                e.name AS end_name,
                p.distance_meters,
                p.status,
                p.is_accessible,
                p.path_name,
                p.is_bidirectional
            FROM paths p
            JOIN locations s ON s.id = p.start_location_id
            JOIN locations e ON e.id = p.end_location_id
            WHERE p.id = ?
            """,
            (path_id,),
        ).fetchone()
    return dict(row)


def update_path(
    path_id: int,
    data: Dict[str, Any],
    db_path: str = DATABASE_PATH,
) -> Optional[Dict[str, Any]]:
    """Update path status, accessibility, distance, or name."""
    with open_db(db_path) as conn:
        existing = conn.execute("SELECT * FROM paths WHERE id = ?", (path_id,)).fetchone()
        if not existing:
            return None

        distance = float(data.get("distance_meters", existing["distance_meters"]))
        status = data.get("status", existing["status"])
        is_accessible = int(data.get("is_accessible", existing["is_accessible"]))
        path_name = str(data.get("path_name", existing["path_name"])).strip() or existing["path_name"]
        is_bidirectional = int(data.get("is_bidirectional", existing["is_bidirectional"]))

        conn.execute(
            """
            UPDATE paths
            SET distance_meters = ?, status = ?, is_accessible = ?, path_name = ?, is_bidirectional = ?
            WHERE id = ?
            """,
            (distance, status, is_accessible, path_name, is_bidirectional, path_id),
        )
        row = conn.execute(
            """
            SELECT
                p.id,
                p.start_location_id,
                s.name AS start_name,
                p.end_location_id,
                e.name AS end_name,
                p.distance_meters,
                p.status,
                p.is_accessible,
                p.path_name,
                p.is_bidirectional
            FROM paths p
            JOIN locations s ON s.id = p.start_location_id
            JOIN locations e ON e.id = p.end_location_id
            WHERE p.id = ?
            """,
            (path_id,),
        ).fetchone()
    return dict(row) if row else None


def delete_path(path_id: int, db_path: str = DATABASE_PATH) -> bool:
    """Delete a walking path by ID."""
    with open_db(db_path) as conn:
        cur = conn.execute("DELETE FROM paths WHERE id = ?", (path_id,))
        return cur.rowcount > 0


if __name__ == "__main__":
    init_db()
    print(f"Database initialized at: {DATABASE_PATH}")
    print("Locations:", len(fetch_all_locations()))
    print("Paths:", len(fetch_all_paths()))
