"""Flask REST API and static frontend server for Campus Shortest Path Navigation System."""

import sqlite3
from typing import Any, Dict, Optional, Tuple

from flask import Flask, jsonify, request, send_from_directory

from backend.config import DATABASE_PATH, FRONTEND_DIR, SERVER_HOST, SERVER_PORT
from backend.database import (
    create_location,
    create_path,
    delete_location,
    delete_path,
    fetch_all_locations,
    fetch_all_paths,
    fetch_location_by_id,
    haversine_meters,
    init_db,
    update_location,
    update_path,
)
from backend.graph import CampusGraph, find_alternative_route


def create_app(db_path: str = DATABASE_PATH) -> Flask:
    """Application factory creating and configuring the Flask app."""
    app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
    app.config["DATABASE_PATH"] = db_path

    # Ensure database schema and demo records exist on startup
    init_db(db_path=db_path)

    # ------------------------------------------------------------------
    # Frontend Static Routes
    # ------------------------------------------------------------------
    @app.get("/")
    def serve_index():
        """Serve the main single-page campus navigation dashboard."""
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.get("/api/health")
    def health_check():
        """Simple health check endpoint for deployment verification."""
        return jsonify({"status": "ok", "service": "Campus Shortest Path Navigation System"}), 200

    # ------------------------------------------------------------------
    # Location Endpoints
    # ------------------------------------------------------------------
    @app.get("/api/locations")
    def get_locations():
        """Return campus locations, with optional junction filter and search query."""
        include_junctions_param = request.args.get("include_junctions", "true").lower()
        include_junctions = include_junctions_param != "false"
        search_query = request.args.get("search", "").strip().lower()

        locations = fetch_all_locations(
            include_junctions=include_junctions,
            db_path=app.config["DATABASE_PATH"],
        )

        if search_query:
            locations = [
                loc
                for loc in locations
                if search_query in loc["name"].lower()
                or search_query in (loc.get("description") or "").lower()
                or search_query in (loc.get("category") or "").lower()
            ]

        return jsonify({"count": len(locations), "locations": locations}), 200

    @app.get("/api/locations/<int:location_id>")
    def get_location(location_id: int):
        """Return details for a single campus location by ID."""
        location = fetch_location_by_id(location_id, db_path=app.config["DATABASE_PATH"])
        if not location:
            return jsonify({"error": f"Location with ID {location_id} was not found."}), 404
        return jsonify({"location": location}), 200

    @app.post("/api/locations")
    def add_location():
        """Create a new campus location or junction (Admin feature)."""
        payload, err = _get_json_body()
        if err:
            return err

        valid, msg = _validate_location_payload(payload, partial=False)
        if not valid:
            return jsonify({"error": msg}), 400

        try:
            created = create_location(payload, db_path=app.config["DATABASE_PATH"])
        except sqlite3.IntegrityError:
            return jsonify({"error": "A location with that name already exists."}), 409

        return jsonify({"message": "Location created.", "location": created}), 201

    @app.put("/api/locations/<int:location_id>")
    def edit_location(location_id: int):
        """Update an existing campus location (Admin feature)."""
        payload, err = _get_json_body()
        if err:
            return err

        valid, msg = _validate_location_payload(payload, partial=True)
        if not valid:
            return jsonify({"error": msg}), 400

        try:
            updated = update_location(location_id, payload, db_path=app.config["DATABASE_PATH"])
        except sqlite3.IntegrityError:
            return jsonify({"error": "Another location already uses that name."}), 409

        if not updated:
            return jsonify({"error": f"Location with ID {location_id} was not found."}), 404
        return jsonify({"message": "Location updated.", "location": updated}), 200

    @app.delete("/api/locations/<int:location_id>")
    def remove_location(location_id: int):
        """Delete a campus location and any connected paths (Admin feature)."""
        deleted = delete_location(location_id, db_path=app.config["DATABASE_PATH"])
        if not deleted:
            return jsonify({"error": f"Location with ID {location_id} was not found."}), 404
        return jsonify({"message": f"Location {location_id} deleted."}), 200

    # ------------------------------------------------------------------
    # Walking Path Endpoints
    # ------------------------------------------------------------------
    @app.get("/api/paths")
    def get_paths():
        """Return all campus walking path segments."""
        paths = fetch_all_paths(db_path=app.config["DATABASE_PATH"])
        return jsonify({"count": len(paths), "paths": paths}), 200

    @app.post("/api/paths")
    def add_path():
        """Create a new walkable edge between two locations (Admin feature)."""
        payload, err = _get_json_body()
        if err:
            return err

        start_id = _parse_int(payload.get("start_location_id"))
        end_id = _parse_int(payload.get("end_location_id"))
        if start_id is None or end_id is None:
            return jsonify({"error": "Valid start_location_id and end_location_id integers are required."}), 400
        if start_id == end_id:
            return jsonify({"error": "Start and end locations of a path must be different."}), 400

        db = app.config["DATABASE_PATH"]
        start_loc = fetch_location_by_id(start_id, db_path=db)
        end_loc = fetch_location_by_id(end_id, db_path=db)
        if not start_loc or not end_loc:
            return jsonify({"error": "Both start_location_id and end_location_id must exist."}), 404

        distance = payload.get("distance_meters")
        if distance is None or distance == "":
            distance = haversine_meters(
                start_loc["latitude"],
                start_loc["longitude"],
                end_loc["latitude"],
                end_loc["longitude"],
            )
            if distance <= 0:
                distance = 1.0
        else:
            try:
                distance = float(distance)
            except (TypeError, ValueError):
                return jsonify({"error": "distance_meters must be a positive number."}), 400
            if distance <= 0:
                return jsonify({"error": "distance_meters must be greater than 0."}), 400

        status = payload.get("status", "open")
        if status not in ("open", "closed"):
            return jsonify({"error": "status must be 'open' or 'closed'."}), 400

        created = create_path(
            {
                "start_location_id": start_id,
                "end_location_id": end_id,
                "distance_meters": round(distance, 1),
                "status": status,
                "is_accessible": 1 if payload.get("is_accessible", True) else 0,
                "path_name": payload.get("path_name", "Campus Walkway"),
                "is_bidirectional": 1 if payload.get("is_bidirectional", True) else 0,
            },
            db_path=db,
        )
        return jsonify({"message": "Walking path created.", "path": created}), 201

    @app.put("/api/paths/<int:path_id>")
    def edit_path(path_id: int):
        """Update an existing walking path (status, accessibility, distance, name)."""
        payload, err = _get_json_body()
        if err:
            return err

        if "status" in payload and payload["status"] not in ("open", "closed"):
            return jsonify({"error": "status must be 'open' or 'closed'."}), 400

        if "distance_meters" in payload:
            try:
                dist = float(payload["distance_meters"])
            except (TypeError, ValueError):
                return jsonify({"error": "distance_meters must be a positive number."}), 400
            if dist <= 0:
                return jsonify({"error": "distance_meters must be greater than 0."}), 400

        updated = update_path(path_id, payload, db_path=app.config["DATABASE_PATH"])
        if not updated:
            return jsonify({"error": f"Walking path with ID {path_id} was not found."}), 404
        return jsonify({"message": "Walking path updated.", "path": updated}), 200

    @app.delete("/api/paths/<int:path_id>")
    def remove_path(path_id: int):
        """Delete a walking path by ID."""
        deleted = delete_path(path_id, db_path=app.config["DATABASE_PATH"])
        if not deleted:
            return jsonify({"error": f"Walking path with ID {path_id} was not found."}), 404
        return jsonify({"message": f"Walking path {path_id} deleted."}), 200

    # ------------------------------------------------------------------
    # Shortest Path Routing Endpoint
    # ------------------------------------------------------------------
    @app.post("/api/route")
    def calculate_route():
        """Calculate the shortest walking route between start_id and end_id."""
        payload, err = _get_json_body()
        if err:
            return err

        start_id = _parse_int(payload.get("start_id"))
        end_id = _parse_int(payload.get("end_id"))
        if start_id is None or end_id is None:
            return jsonify({"error": "Valid integer 'start_id' and 'end_id' are required."}), 400

        algorithm = str(payload.get("algorithm", "dijkstra")).lower().strip()
        if algorithm not in ("dijkstra", "astar"):
            return jsonify({"error": "Invalid algorithm. Choose 'dijkstra' or 'astar'."}), 400

        avoid_closed = bool(payload.get("avoid_closed", True))
        accessible_only = bool(payload.get("accessible_only", False))
        include_alternative = bool(payload.get("include_alternative", True))

        db = app.config["DATABASE_PATH"]
        start_loc = fetch_location_by_id(start_id, db_path=db)
        end_loc = fetch_location_by_id(end_id, db_path=db)

        if not start_loc:
            return jsonify({"error": f"Starting location ID {start_id} does not exist."}), 404
        if not end_loc:
            return jsonify({"error": f"Destination location ID {end_id} does not exist."}), 404

        locations = fetch_all_locations(include_junctions=True, db_path=db)
        paths = fetch_all_paths(db_path=db)

        graph = CampusGraph.from_records(
            locations=locations,
            paths=paths,
            avoid_closed=avoid_closed,
            accessible_only=accessible_only,
        )

        primary = (
            graph.a_star(start_id, end_id)
            if algorithm == "astar"
            else graph.dijkstra(start_id, end_id)
        )

        if not primary.get("found"):
            # Provide helpful diagnostic context when filters block the only route
            hint = ""
            if accessible_only:
                unfiltered_accessible = CampusGraph.from_records(
                    locations, paths, avoid_closed=avoid_closed, accessible_only=False
                ).dijkstra(start_id, end_id)
                if unfiltered_accessible.get("found"):
                    hint = " Try turning off 'Accessible Route Only' (only stairs are currently available)."
            elif avoid_closed:
                unfiltered_closed = CampusGraph.from_records(
                    locations, paths, avoid_closed=False, accessible_only=accessible_only
                ).dijkstra(start_id, end_id)
                if unfiltered_closed.get("found"):
                    hint = " All connecting walkways to this location are currently closed."

            return (
                jsonify(
                    {
                        "found": False,
                        "error": primary.get("error", "No route available.") + hint,
                        "start": start_loc,
                        "destination": end_loc,
                    }
                ),
                422,
            )

        alternative = None
        if include_alternative and start_id != end_id:
            alternative = find_alternative_route(
                locations=locations,
                paths=paths,
                start_id=start_id,
                end_id=end_id,
                primary_route=primary,
                avoid_closed=avoid_closed,
                accessible_only=accessible_only,
                algorithm=algorithm,
            )

        response = {
            **primary,
            "start": start_loc,
            "destination": end_loc,
            "options": {
                "algorithm": algorithm,
                "avoid_closed": avoid_closed,
                "accessible_only": accessible_only,
            },
            "alternative_route": alternative,
        }
        return jsonify(response), 200

    return app


def _get_json_body() -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[Any, int]]]:
    """Safely extract a JSON object from the Flask request body."""
    if not request.is_json:
        return None, (jsonify({"error": "Request body must be valid JSON."}), 400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, (jsonify({"error": "Malformed JSON payload."}), 400)
    return data, None


def _parse_int(value: Any) -> Optional[int]:
    """Parse an integer value strictly (rejecting booleans and non-numeric strings)."""
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _validate_location_payload(
    payload: Dict[str, Any], partial: bool = False
) -> Tuple[bool, str]:
    """Validate incoming campus location attributes."""
    if not partial:
        for field in ("name", "latitude", "longitude", "description"):
            if field not in payload or str(payload[field]).strip() == "":
                return False, f"Field '{field}' is required."

    if "name" in payload and not str(payload["name"]).strip():
        return False, "Field 'name' cannot be empty."

    if "description" in payload and not str(payload["description"]).strip():
        return False, "Field 'description' cannot be empty."

    if "latitude" in payload:
        try:
            lat = float(payload["latitude"])
        except (TypeError, ValueError):
            return False, "Latitude must be a valid number."
        if not (-90.0 <= lat <= 90.0):
            return False, "Latitude must be between -90 and 90."

    if "longitude" in payload:
        try:
            lon = float(payload["longitude"])
        except (TypeError, ValueError):
            return False, "Longitude must be a valid number."
        if not (-180.0 <= lon <= 180.0):
            return False, "Longitude must be between -180 and 180."

    if "node_type" in payload and payload["node_type"] not in (
        "building",
        "entrance",
        "junction",
    ):
        return False, "node_type must be 'building', 'entrance', or 'junction'."

    return True, ""


app = create_app()

if __name__ == "__main__":
    app.run(host=SERVER_HOST, port=SERVER_PORT, debug=False)

