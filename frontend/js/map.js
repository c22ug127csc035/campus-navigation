/**
 * map.js — Leaflet.js & OpenStreetMap integration for Campus Navigation.
 *
 * Responsibilities:
 * - Initialize OpenStreetMap tile layer with proper attribution
 * - Render campus buildings, entrances, junctions, and walkable paths
 * - Highlight start/destination points and the computed shortest route
 * - Display optional alternative routes and auto-zoom to active routes
 */

window.CampusMap = (function () {
  let map = null;
  let networkLayer = null;
  let markersLayer = null;
  let routeLayer = null;
  let altRouteLayer = null;
  const markerById = new Map();

  /**
   * Escape HTML special characters before injecting text into Leaflet popups.
   */
  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  /**
   * Initialize the Leaflet map and OpenStreetMap tile layer.
   */
  function init(containerId = "campus-map") {
    if (map) return map;

    map = L.map(containerId, {
      center: [12.9716, 77.5945],
      zoom: 17,
      attributionControl: true,
    });

    // Standard OpenStreetMap tile server following OSM attribution policy
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors',
    }).addTo(map);

    networkLayer = L.layerGroup().addTo(map);
    markersLayer = L.layerGroup().addTo(map);
    altRouteLayer = L.layerGroup().addTo(map);
    routeLayer = L.layerGroup().addTo(map);

    return map;
  }

  /**
   * Render all walkable campus path segments underneath the route highlight.
   */
  function drawNetwork(locations, paths) {
    if (!map) return;
    networkLayer.clearLayers();

    const locById = new Map(locations.map((loc) => [loc.id, loc]));

    paths.forEach((path) => {
      const start = locById.get(path.start_location_id);
      const end = locById.get(path.end_location_id);
      if (!start || !end) return;

      let style = {
        color: "#64748b",
        weight: 3,
        opacity: 0.55,
      };

      let statusLabel = "Open Walkway";
      if (path.status === "closed") {
        style = {
          color: "#dc2626",
          weight: 3,
          opacity: 0.75,
          dashArray: "6, 6",
        };
        statusLabel = "Closed (Maintenance)";
      } else if (!path.is_accessible) {
        style = {
          color: "#d97706",
          weight: 3,
          opacity: 0.75,
          dashArray: "2, 6",
        };
        statusLabel = "Open (Stairs / Non-Accessible)";
      }

      const line = L.polyline(
        [
          [start.latitude, start.longitude],
          [end.latitude, end.longitude],
        ],
        style
      );

      line.bindTooltip(
        `${escapeHtml(path.path_name)} — ${path.distance_meters} m (${statusLabel})`,
        { sticky: true }
      );
      line.addTo(networkLayer);
    });
  }

  /**
   * Render campus building markers and junction nodes with interactive popups.
   */
  function drawLocations(locations, onQuickSelect) {
    if (!map) return;
    markersLayer.clearLayers();
    markerById.clear();

    const bounds = [];

    locations.forEach((loc) => {
      const latLng = [loc.latitude, loc.longitude];
      bounds.push(latLng);

      const isJunction = loc.node_type === "junction";
      const isEntrance = loc.node_type === "entrance";

      const marker = L.circleMarker(latLng, {
        radius: isJunction ? 4 : isEntrance ? 8 : 7,
        color: "#ffffff",
        weight: 2,
        fillColor: isJunction ? "#64748b" : isEntrance ? "#0f766e" : "#1d4ed8",
        fillOpacity: isJunction ? 0.8 : 0.95,
      });

      if (!isJunction) {
        marker.bindTooltip(escapeHtml(loc.name), {
          permanent: true,
          direction: "top",
          offset: [0, -8],
          className: "campus-label",
        });
      } else {
        marker.bindTooltip(escapeHtml(loc.name), { direction: "top" });
      }

      const hoursHtml = loc.opening_hours
        ? `<div><strong>Hours:</strong> ${escapeHtml(loc.opening_hours)}</div>`
        : "";
      const facilitiesHtml = loc.facilities
        ? `<div><strong>Facilities:</strong> ${escapeHtml(loc.facilities)}</div>`
        : "";

      const popupContent = document.createElement("div");
      popupContent.innerHTML = `
        <div style="min-width: 190px; font-size: 13px; line-height: 1.4;">
          <strong style="font-size: 14px;">${escapeHtml(loc.name)}</strong>
          <div style="color: #475569; margin: 4px 0;">${escapeHtml(loc.description)}</div>
          ${hoursHtml}
          ${facilitiesHtml}
          <div style="margin-top: 8px; display: flex; gap: 6px;">
            <button type="button" class="popup-set-start" style="padding: 4px 8px; border-radius: 6px; border: none; background: #059669; color: #fff; cursor: pointer; font-size: 12px;">
              Set Start
            </button>
            <button type="button" class="popup-set-end" style="padding: 4px 8px; border-radius: 6px; border: none; background: #dc2626; color: #fff; cursor: pointer; font-size: 12px;">
              Set Destination
            </button>
          </div>
        </div>
      `;

      popupContent.querySelector(".popup-set-start").addEventListener("click", () => {
        if (onQuickSelect) onQuickSelect("start", loc.id);
        marker.closePopup();
      });
      popupContent.querySelector(".popup-set-end").addEventListener("click", () => {
        if (onQuickSelect) onQuickSelect("end", loc.id);
        marker.closePopup();
      });

      marker.bindPopup(popupContent);
      marker.addTo(markersLayer);
      markerById.set(loc.id, marker);
    });

    if (bounds.length > 0) {
      map.fitBounds(bounds, { padding: [45, 45], maxZoom: 18 });
    }
  }

  /**
   * Highlight the shortest route, start/end pins, and optional alternative route.
   */
  function drawRoute(routeData, altRouteData = null, showAlternative = false) {
    if (!map) return;
    clearRoute(false);

    // Optional alternative route drawn underneath primary path
    if (showAlternative && altRouteData && altRouteData.found && altRouteData.coordinates.length > 1) {
      L.polyline(altRouteData.coordinates, {
        color: "#7c3aed",
        weight: 5,
        opacity: 0.8,
        dashArray: "8, 8",
      })
        .bindTooltip(`Alternative Route: ${altRouteData.total_distance_meters} m`)
        .addTo(altRouteLayer);
    }

    const coords = routeData.coordinates || [];
    if (coords.length > 1) {
      // Soft outer halo for contrast over map streets
      L.polyline(coords, {
        color: "#93c5fd",
        weight: 10,
        opacity: 0.55,
      }).addTo(routeLayer);

      // Primary shortest walking path
      L.polyline(coords, {
        color: "#2563eb",
        weight: 5,
        opacity: 0.95,
      })
        .bindTooltip(
          `Shortest Route: ${routeData.total_distance_meters} m (~${routeData.estimated_time_minutes} min)`
        )
        .addTo(routeLayer);
    }

    if (routeData.start) {
      L.circleMarker([routeData.start.latitude, routeData.start.longitude], {
        radius: 10,
        color: "#ffffff",
        weight: 3,
        fillColor: "#059669",
        fillOpacity: 1,
      })
        .bindPopup(`<strong>Start:</strong> ${escapeHtml(routeData.start.name)}`)
        .addTo(routeLayer);
    }

    if (routeData.destination) {
      L.circleMarker([routeData.destination.latitude, routeData.destination.longitude], {
        radius: 10,
        color: "#ffffff",
        weight: 3,
        fillColor: "#dc2626",
        fillOpacity: 1,
      })
        .bindPopup(`<strong>Destination:</strong> ${escapeHtml(routeData.destination.name)}`)
        .addTo(routeLayer);
    }

    // Auto-zoom to fit the selected route cleanly
    if (coords.length > 0) {
      map.fitBounds(coords, { padding: [60, 60], maxZoom: 18 });
    }
  }

  /**
   * Clear highlighted route layers from the map.
   */
  function clearRoute(resetZoom = true) {
    if (!map) return;
    routeLayer.clearLayers();
    altRouteLayer.clearLayers();

    if (resetZoom && markerById.size > 0) {
      const allCoords = [];
      markerById.forEach((m) => allCoords.push(m.getLatLng()));
      map.fitBounds(allCoords, { padding: [45, 45], maxZoom: 18 });
    }
  }

  /**
   * Pan to a specific location and open its popup card.
   */
  function focusLocation(locationId) {
    const marker = markerById.get(Number(locationId));
    if (!marker || !map) return;
    map.setView(marker.getLatLng(), 18, { animate: true });
    marker.openPopup();
  }

  return {
    init,
    drawNetwork,
    drawLocations,
    drawRoute,
    clearRoute,
    focusLocation,
  };
})();

