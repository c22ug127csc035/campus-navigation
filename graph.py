"""Weighted Campus Graph, Dijkstra's Shortest Path, and A* Search Algorithms.

This module models the campus pedestrian network as a weighted graph:
- Vertices (Nodes): Campus buildings, entrances, and walkway junctions.
- Edges: Actual walkable paths connecting two vertices.
- Weights: Walking distance in meters.
"""

from dataclasses import dataclass
import heapq
import math
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.config import WALKING_SPEED_MPS
from backend.database import haversine_meters


@dataclass(frozen=True)
class Edge:
    """Represents a directed walkable connection from one vertex to another."""

    path_id: int
    source_id: int
    target_id: int
    weight: float
    path_name: str
    status: str
    is_accessible: bool


class CampusGraph:
    """Adjacency-list representation of a weighted campus walking graph."""

    def __init__(self) -> None:
        # Maps location_id -> location metadata dict (name, latitude, longitude, etc.)
        self.nodes: Dict[int, Dict[str, Any]] = {}
        # Maps location_id -> list of outgoing Edge objects
        self.adjacency: Dict[int, List[Edge]] = {}

    def add_node(self, location: Dict[str, Any]) -> None:
        """Register a campus location (vertex) in the graph."""
        loc_id = int(location["id"])
        self.nodes[loc_id] = location
        if loc_id not in self.adjacency:
            self.adjacency[loc_id] = []

    def add_edge(
        self,
        path_id: int,
        start_id: int,
        end_id: int,
        distance_meters: float,
        path_name: str = "Campus Walkway",
        status: str = "open",
        is_accessible: bool = True,
        bidirectional: bool = True,
    ) -> None:
        """Add a walkable edge (and reverse edge if bidirectional) to the graph."""
        if start_id not in self.nodes or end_id not in self.nodes:
            return

        self.adjacency[start_id].append(
            Edge(
                path_id=path_id,
                source_id=start_id,
                target_id=end_id,
                weight=float(distance_meters),
                path_name=path_name,
                status=status,
                is_accessible=is_accessible,
            )
        )
        if bidirectional:
            self.adjacency[end_id].append(
                Edge(
                    path_id=path_id,
                    source_id=end_id,
                    target_id=start_id,
                    weight=float(distance_meters),
                    path_name=path_name,
                    status=status,
                    is_accessible=is_accessible,
                )
            )

    @classmethod
    def from_records(
        cls,
        locations: List[Dict[str, Any]],
        paths: List[Dict[str, Any]],
        avoid_closed: bool = True,
        accessible_only: bool = False,
        excluded_path_ids: Optional[Set[int]] = None,
    ) -> "CampusGraph":
        """Build a weighted graph from database location and path records."""
        graph = cls()
        excluded = excluded_path_ids or set()

        for loc in locations:
            graph.add_node(loc)

        for path in paths:
            path_id = int(path["id"])
            if path_id in excluded:
                continue
            if avoid_closed and path["status"] != "open":
                continue
            if accessible_only and not bool(path["is_accessible"]):
                continue

            graph.add_edge(
                path_id=path_id,
                start_id=int(path["start_location_id"]),
                end_id=int(path["end_location_id"]),
                distance_meters=float(path["distance_meters"]),
                path_name=path.get("path_name", "Campus Walkway"),
                status=path["status"],
                is_accessible=bool(path["is_accessible"]),
                bidirectional=bool(path.get("is_bidirectional", 1)),
            )
        return graph

    def dijkstra(self, start_id: int, end_id: int) -> Dict[str, Any]:
        """Compute the shortest walking path using Dijkstra's algorithm.

        How Dijkstra works:
        1. Initialize the distance to every vertex as infinity, except start_id = 0.
        2. Use a min-heap (priority queue) to always visit the unvisited vertex
           with the smallest known distance from the start.
        3. For each outgoing walkable edge (u -> v with weight w), check if going
           through u produces a shorter path to v (relaxation step).
        4. Stop early once end_id is popped from the priority queue, because its
           shortest distance is now finalized (all edge weights are positive).
        5. Backtrack using the `previous_edge` map to reconstruct the route.
        """
        if start_id not in self.nodes or end_id not in self.nodes:
            return {
                "found": False,
                "algorithm": "dijkstra",
                "error": "Starting or destination location does not exist.",
            }

        if start_id == end_id:
            node = self.nodes[start_id]
            return {
                "found": True,
                "algorithm": "dijkstra",
                "node_ids": [start_id],
                "locations": [node],
                "coordinates": [[node["latitude"], node["longitude"]]],
                "total_distance_meters": 0.0,
                "estimated_time_seconds": 0,
                "estimated_time_minutes": 0.0,
                "steps": [],
                "edge_path_ids": [],
                "visited_count": 1,
            }

        distances: Dict[int, float] = {node_id: math.inf for node_id in self.nodes}
        distances[start_id] = 0.0

        # Stores the Edge used to reach each vertex along the shortest path
        previous_edge: Dict[int, Edge] = {}
        visited: Set[int] = set()

        # Priority queue entries: (cumulative_distance, tie_breaker_id, node_id)
        min_heap: List[Tuple[float, int, int]] = [(0.0, start_id, start_id)]

        while min_heap:
            current_dist, _, current_id = heapq.heappop(min_heap)

            if current_id in visited:
                continue
            visited.add(current_id)

            # Destination finalized with minimum possible walking distance
            if current_id == end_id:
                break

            # Skip stale heap entries
            if current_dist > distances[current_id]:
                continue

            for edge in self.adjacency.get(current_id, []):
                neighbor_id = edge.target_id
                if neighbor_id in visited:
                    continue

                new_dist = current_dist + edge.weight
                if new_dist < distances[neighbor_id]:
                    distances[neighbor_id] = new_dist
                    previous_edge[neighbor_id] = edge
                    heapq.heappush(min_heap, (new_dist, neighbor_id, neighbor_id))

        if math.isinf(distances[end_id]):
            return {
                "found": False,
                "algorithm": "dijkstra",
                "error": "No walkable route is available between the selected locations.",
                "visited_count": len(visited),
            }

        return self._build_route_response(
            start_id=start_id,
            end_id=end_id,
            previous_edge=previous_edge,
            total_distance=distances[end_id],
            algorithm="dijkstra",
            visited_count=len(visited),
        )

    def a_star(self, start_id: int, end_id: int) -> Dict[str, Any]:
        """Compute the shortest walking path using the A* search algorithm.

        How A* improves on Dijkstra:
        - Dijkstra orders vertices by g(n) = actual distance from start.
        - A* orders vertices by f(n) = g(n) + h(n), where h(n) is the straight-line
          (Haversine) distance from vertex n to the destination.
        - Because straight-line distance never overestimates actual walking distance,
          h(n) is an admissible heuristic, guaranteeing the exact shortest path
          while usually exploring fewer vertices toward the target.
        """
        if start_id not in self.nodes or end_id not in self.nodes:
            return {
                "found": False,
                "algorithm": "astar",
                "error": "Starting or destination location does not exist.",
            }

        if start_id == end_id:
            node = self.nodes[start_id]
            return {
                "found": True,
                "algorithm": "astar",
                "node_ids": [start_id],
                "locations": [node],
                "coordinates": [[node["latitude"], node["longitude"]]],
                "total_distance_meters": 0.0,
                "estimated_time_seconds": 0,
                "estimated_time_minutes": 0.0,
                "steps": [],
                "edge_path_ids": [],
                "visited_count": 1,
            }

        goal = self.nodes[end_id]

        def heuristic(node_id: int) -> float:
            node = self.nodes[node_id]
            return haversine_meters(
                node["latitude"], node["longitude"], goal["latitude"], goal["longitude"]
            )

        g_score: Dict[int, float] = {node_id: math.inf for node_id in self.nodes}
        g_score[start_id] = 0.0

        previous_edge: Dict[int, Edge] = {}
        closed_set: Set[int] = set()

        # Priority queue entries: (f_score = g + h, g_score, node_id)
        open_heap: List[Tuple[float, float, int]] = [(heuristic(start_id), 0.0, start_id)]

        while open_heap:
            _, current_g, current_id = heapq.heappop(open_heap)

            if current_id in closed_set:
                continue
            closed_set.add(current_id)

            if current_id == end_id:
                break

            if current_g > g_score[current_id]:
                continue

            for edge in self.adjacency.get(current_id, []):
                neighbor_id = edge.target_id
                if neighbor_id in closed_set:
                    continue

                tentative_g = current_g + edge.weight
                if tentative_g < g_score[neighbor_id]:
                    g_score[neighbor_id] = tentative_g
                    previous_edge[neighbor_id] = edge
                    f_score = tentative_g + heuristic(neighbor_id)
                    heapq.heappush(open_heap, (f_score, tentative_g, neighbor_id))

        if math.isinf(g_score[end_id]):
            return {
                "found": False,
                "algorithm": "astar",
                "error": "No walkable route is available between the selected locations.",
                "visited_count": len(closed_set),
            }

        return self._build_route_response(
            start_id=start_id,
            end_id=end_id,
            previous_edge=previous_edge,
            total_distance=g_score[end_id],
            algorithm="astar",
            visited_count=len(closed_set),
        )

    def _build_route_response(
        self,
        start_id: int,
        end_id: int,
        previous_edge: Dict[int, Edge],
        total_distance: float,
        algorithm: str,
        visited_count: int,
    ) -> Dict[str, Any]:
        """Reconstruct ordered nodes, coordinates, time estimate, and step directions."""
        edges_reversed: List[Edge] = []
        cursor = end_id
        while cursor != start_id:
            edge = previous_edge[cursor]
            edges_reversed.append(edge)
            cursor = edge.source_id

        edges = list(reversed(edges_reversed))
        node_ids = [start_id] + [edge.target_id for edge in edges]
        locations = [self.nodes[nid] for nid in node_ids]
        coordinates = [[loc["latitude"], loc["longitude"]] for loc in locations]

        total_rounded = round(total_distance, 1)
        est_seconds = int(math.ceil(total_rounded / WALKING_SPEED_MPS)) if total_rounded > 0 else 0
        est_minutes = round(est_seconds / 60.0, 1)

        steps = self._generate_directions(edges)

        return {
            "found": True,
            "algorithm": algorithm,
            "node_ids": node_ids,
            "locations": locations,
            "coordinates": coordinates,
            "total_distance_meters": total_rounded,
            "estimated_time_seconds": est_seconds,
            "estimated_time_minutes": est_minutes,
            "steps": steps,
            "edge_path_ids": [edge.path_id for edge in edges],
            "visited_count": visited_count,
        }

    def _generate_directions(self, edges: List[Edge]) -> List[Dict[str, Any]]:
        """Build human-readable walking directions with compass bearings and turn hints."""
        steps: List[Dict[str, Any]] = []
        prev_bearing: Optional[float] = None

        for idx, edge in enumerate(edges, start=1):
            src = self.nodes[edge.source_id]
            dst = self.nodes[edge.target_id]
            bearing = _initial_bearing_degrees(
                src["latitude"], src["longitude"], dst["latitude"], dst["longitude"]
            )
            compass = _bearing_to_compass(bearing)

            if prev_bearing is None:
                instruction = (
                    f"Start from {src['name']} and head {compass} along "
                    f"{edge.path_name} toward {dst['name']}."
                )
            else:
                turn = _turn_instruction(prev_bearing, bearing)
                instruction = (
                    f"{turn} onto {edge.path_name} ({compass}) toward {dst['name']}."
                )

            steps.append(
                {
                    "step_number": idx,
                    "from_id": src["id"],
                    "from_name": src["name"],
                    "to_id": dst["id"],
                    "to_name": dst["name"],
                    "path_id": edge.path_id,
                    "path_name": edge.path_name,
                    "distance_meters": round(edge.weight, 1),
                    "is_accessible": edge.is_accessible,
                    "compass_direction": compass,
                    "instruction": instruction,
                }
            )
            prev_bearing = bearing

        return steps


def find_alternative_route(
    locations: List[Dict[str, Any]],
    paths: List[Dict[str, Any]],
    start_id: int,
    end_id: int,
    primary_route: Dict[str, Any],
    avoid_closed: bool = True,
    accessible_only: bool = False,
    algorithm: str = "dijkstra",
) -> Optional[Dict[str, Any]]:
    """Find the best distinct alternative route by temporarily excluding one primary edge at a time."""
    if not primary_route.get("found") or not primary_route.get("edge_path_ids"):
        return None

    best_alt: Optional[Dict[str, Any]] = None
    primary_nodes = tuple(primary_route["node_ids"])

    for edge_id in primary_route["edge_path_ids"]:
        alt_graph = CampusGraph.from_records(
            locations=locations,
            paths=paths,
            avoid_closed=avoid_closed,
            accessible_only=accessible_only,
            excluded_path_ids={edge_id},
        )
        candidate = (
            alt_graph.a_star(start_id, end_id)
            if algorithm == "astar"
            else alt_graph.dijkstra(start_id, end_id)
        )
        if not candidate.get("found"):
            continue
        if tuple(candidate["node_ids"]) == primary_nodes:
            continue

        if (
            best_alt is None
            or candidate["total_distance_meters"] < best_alt["total_distance_meters"]
        ):
            best_alt = candidate

    return best_alt


def _initial_bearing_degrees(
    lat1: float, lon1: float, lat2: float, lon2: float
) -> float:
    """Calculate compass bearing in degrees [0, 360) from point 1 to point 2."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_lon = math.radians(lon2 - lon1)

    y = math.sin(d_lon) * math.cos(phi2)
    x = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(d_lon)
    bearing = math.degrees(math.atan2(y, x))
    return (bearing + 360.0) % 360.0


def _bearing_to_compass(bearing: float) -> str:
    """Convert a degree bearing into an 8-point cardinal compass label."""
    directions = ["North", "Northeast", "East", "Southeast", "South", "Southwest", "West", "Northwest"]
    index = int((bearing + 22.5) // 45) % 8
    return directions[index]


def _turn_instruction(prev_bearing: float, next_bearing: float) -> str:
    """Determine whether the walker goes straight, turns left, or turns right."""
    delta = (next_bearing - prev_bearing + 540.0) % 360.0 - 180.0
    if -25.0 <= delta <= 25.0:
        return "Continue straight"
    if 25.0 < delta <= 135.0:
        return "Turn right"
    if -135.0 <= delta < -25.0:
        return "Turn left"
    return "Turn around"

