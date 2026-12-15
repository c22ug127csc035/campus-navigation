"""Automated test suite for Campus Shortest Path Navigation System (Phase 9)."""

import os
import tempfile
import unittest

from backend.app import create_app
from backend.database import fetch_all_locations, fetch_all_paths, init_db
from backend.graph import CampusGraph


class CampusNavigationTests(unittest.TestCase):
    """End-to-end tests covering Dijkstra, A*, REST API, and edge cases."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_campus.db")
        init_db(db_path=self.db_path, seed_demo=True)

        self.app = create_app(db_path=self.db_path)
        self.client = self.app.test_client()

        locs = fetch_all_locations(include_junctions=True, db_path=self.db_path)
        self.name_to_id = {loc["name"]: loc["id"] for loc in locs}
        self.paths = fetch_all_paths(db_path=self.db_path)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def _post_route(self, start_name: str, end_name: str, **extra):
        payload = {
            "start_id": self.name_to_id[start_name],
            "end_id": self.name_to_id[end_name],
            **extra,
        }
        return self.client.post("/api/route", json=payload)

    def test_1_main_gate_to_library(self) -> None:
        """Main Gate -> Library should follow open walkways and match A*."""
        res = self._post_route("Main Gate", "Library")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["found"])
        names = [loc["name"] for loc in data["locations"]]
        self.assertEqual(names, ["Main Gate", "South Plaza Junction", "Central Junction", "Library"])

        # Cross-check exact edge weight sum
        expected_dist = round(
            sum(
                p["distance_meters"]
                for p in self.paths
                if p["path_name"]
                in ("Main Entrance Boulevard", "Central Avenue South", "Library Front Walkway")
            ),
            1,
        )
        self.assertAlmostEqual(data["total_distance_meters"], expected_dist, places=1)

        # Verify A* produces identical optimal distance
        res_astar = self._post_route("Main Gate", "Library", algorithm="astar")
        self.assertEqual(res_astar.status_code, 200)
        self.assertAlmostEqual(
            res_astar.get_json()["total_distance_meters"],
            data["total_distance_meters"],
            places=1,
        )

    def test_2_main_gate_to_canteen(self) -> None:
        """Main Gate -> Canteen should route via South Plaza Junction."""
        res = self._post_route("Main Gate", "Canteen")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["found"])
        names = [loc["name"] for loc in data["locations"]]
        self.assertEqual(names, ["Main Gate", "South Plaza Junction", "Canteen"])
        self.assertGreater(data["total_distance_meters"], 0)
        self.assertGreater(data["estimated_time_seconds"], 0)

    def test_3_library_to_cse_department(self) -> None:
        """Library -> CSE Department uses the direct West Academic Corridor."""
        res = self._post_route("Library", "CSE Department")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["found"])
        names = [loc["name"] for loc in data["locations"]]
        self.assertEqual(names, ["Library", "CSE Department"])
        self.assertIsNotNone(data["alternative_route"])

    def test_4_canteen_to_auditorium_and_accessible_option(self) -> None:
        """Canteen -> Auditorium uses stairs normally, and avoids stairs when accessible_only=True."""
        normal_res = self._post_route("Canteen", "Auditorium", accessible_only=False)
        self.assertEqual(normal_res.status_code, 200)
        normal_data = normal_res.get_json()
        normal_names = [loc["name"] for loc in normal_data["locations"]]
        self.assertIn("East Walkway Junction", normal_names)

        accessible_res = self._post_route("Canteen", "Auditorium", accessible_only=True)
        self.assertEqual(accessible_res.status_code, 200)
        acc_data = accessible_res.get_json()
        # Every step in accessible mode must be accessible
        self.assertTrue(all(step["is_accessible"] for step in acc_data["steps"]))
        self.assertGreater(acc_data["total_distance_meters"], normal_data["total_distance_meters"])

    def test_5_same_start_and_destination(self) -> None:
        """Same start and destination returns 0 meters and 0 seconds."""
        res = self._post_route("Library", "Library")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data["found"])
        self.assertEqual(data["total_distance_meters"], 0.0)
        self.assertEqual(data["estimated_time_seconds"], 0)
        self.assertEqual(len(data["locations"]), 1)

    def test_6_invalid_location_id(self) -> None:
        """Unknown or malformed location IDs return proper 404/400 error responses."""
        res_missing = self.client.post("/api/route", json={"start_id": 1, "end_id": 99999})
        self.assertEqual(res_missing.status_code, 404)
        self.assertIn("error", res_missing.get_json())

        res_bad = self.client.post("/api/route", json={"start_id": "abc", "end_id": 2})
        self.assertEqual(res_bad.status_code, 400)
        self.assertIn("error", res_bad.get_json())

    def test_7_no_available_route(self) -> None:
        """Routing to the isolated Old Observatory returns 422 with clear error message."""
        res = self._post_route("Main Gate", "Old Observatory")
        self.assertEqual(res.status_code, 422)
        data = res.get_json()
        self.assertFalse(data["found"])
        self.assertIn("No walkable route", data["error"])

    def test_8_closed_walking_path_avoidance(self) -> None:
        """Admin Block -> Library must avoid the closed West Courtyard Path."""
        res = self._post_route("Admin Block", "Library", avoid_closed=True)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        names = [loc["name"] for loc in data["locations"]]
        # Must go around via South Plaza Junction and Central Junction, not directly
        self.assertEqual(names, ["Admin Block", "South Plaza Junction", "Central Junction", "Library"])

        # Closing all paths from Main Gate makes Main Gate -> Library unreachable
        for p in self.paths:
            if p["start_location_id"] == self.name_to_id["Main Gate"] or p["end_location_id"] == self.name_to_id["Main Gate"]:
                self.client.put(f"/api/paths/{p['id']}", json={"status": "closed"})

        blocked_res = self._post_route("Main Gate", "Library", avoid_closed=True)
        self.assertEqual(blocked_res.status_code, 422)
        self.assertFalse(blocked_res.get_json()["found"])

    def test_9_frontend_and_admin_crud(self) -> None:
        """Verify frontend assets serve cleanly and Admin CRUD updates locations/paths."""
        for route in ("/", "/css/style.css", "/js/app.js", "/js/map.js"):
            with self.client.get(route) as res:
                self.assertEqual(res.status_code, 200)

        # Create a new location via Admin API
        create_res = self.client.post(
            "/api/locations",
            json={
                "name": "Innovation Lab",
                "latitude": 12.9732,
                "longitude": 77.5930,
                "description": "Student maker space.",
                "node_type": "building",
            },
        )
        self.assertEqual(create_res.status_code, 201)
        new_id = create_res.get_json()["location"]["id"]

        # Connect it to CSE Department
        path_res = self.client.post(
            "/api/paths",
            json={
                "start_location_id": self.name_to_id["CSE Department"],
                "end_location_id": new_id,
                "path_name": "Innovation Walk",
                "status": "open",
            },
        )
        self.assertEqual(path_res.status_code, 201)

        # Route from Main Gate to the newly added Innovation Lab
        route_res = self.client.post(
            "/api/route",
            json={"start_id": self.name_to_id["Main Gate"], "end_id": new_id},
        )
        self.assertEqual(route_res.status_code, 200)
        self.assertTrue(route_res.get_json()["found"])

        # Clean up created location
        del_res = self.client.delete(f"/api/locations/{new_id}")
        self.assertEqual(del_res.status_code, 200)

    def test_10_dijkstra_matches_exhaustive_shortest_path(self) -> None:
        """Verify Dijkstra returns the true minimum distance across all simple paths."""
        locs = fetch_all_locations(include_junctions=True, db_path=self.db_path)
        graph = CampusGraph.from_records(locs, self.paths, avoid_closed=True)

        def all_simple_min_dist(curr: int, target: int, visited: set) -> float:
            if curr == target:
                return 0.0
            best = float("inf")
            for edge in graph.adjacency[curr]:
                if edge.target_id not in visited:
                    sub = all_simple_min_dist(edge.target_id, target, visited | {edge.target_id})
                    best = min(best, edge.weight + sub)
            return best

        pairs = [
            ("Main Gate", "Library"),
            ("Main Gate", "Canteen"),
            ("Library", "CSE Department"),
            ("Canteen", "Auditorium"),
            ("Main Gate", "Sports Complex"),
        ]
        for start_name, end_name in pairs:
            s_id = self.name_to_id[start_name]
            e_id = self.name_to_id[end_name]
            dijk = graph.dijkstra(s_id, e_id)
            exact = round(all_simple_min_dist(s_id, e_id, {s_id}), 1)
            self.assertAlmostEqual(dijk["total_distance_meters"], exact, places=1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
