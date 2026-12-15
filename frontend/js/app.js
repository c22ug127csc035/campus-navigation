/**
 * app.js — Frontend controller for Campus Shortest Path Navigation System.
 *
 * Responsibilities:
 * - Fetch campus locations and walking paths from Flask REST API
 * - Populate dropdowns, building search, directory, and admin tables
 * - Request shortest & alternative routes and render turn-by-turn directions
 * - Handle Admin CRUD operations (locations and paths) with friendly feedback
 */

document.addEventListener("DOMContentLoaded", () => {
  // Application state
  const state = {
    locations: [],
    paths: [],
    currentRoute: null,
    currentAltRoute: null,
    showAlternativeOnMap: false,
  };

  // DOM References
  const tabBtns = document.querySelectorAll(".tab-btn");
  const tabPanels = document.querySelectorAll(".tab-panel");

  const startSelect = document.getElementById("start-select");
  const endSelect = document.getElementById("end-select");
  const swapBtn = document.getElementById("swap-btn");
  const algorithmSelect = document.getElementById("algorithm-select");
  const avoidClosedCb = document.getElementById("avoid-closed-cb");
  const accessibleOnlyCb = document.getElementById("accessible-only-cb");
  const findRouteBtn = document.getElementById("find-route-btn");
  const clearRouteBtn = document.getElementById("clear-route-btn");

  const searchInput = document.getElementById("building-search");
  const searchResults = document.getElementById("search-results");

  const errorBanner = document.getElementById("error-banner");
  const routeResults = document.getElementById("route-results");
  const algoBadge = document.getElementById("algo-badge");
  const metricDistance = document.getElementById("metric-distance");
  const metricTime = document.getElementById("metric-time");
  const metricStops = document.getElementById("metric-stops");
  const altRouteBox = document.getElementById("alt-route-box");
  const altRouteSummary = document.getElementById("alt-route-summary");
  const toggleAltBtn = document.getElementById("toggle-alt-btn");
  const directionsList = document.getElementById("directions-list");

  const directoryFilter = document.getElementById("directory-filter");
  const directoryList = document.getElementById("directory-list");

  // Admin DOM References
  const adminFeedback = document.getElementById("admin-feedback");
  const locationForm = document.getElementById("location-form");
  const locIdInput = document.getElementById("loc-id");
  const locNameInput = document.getElementById("loc-name");
  const locLatInput = document.getElementById("loc-lat");
  const locLonInput = document.getElementById("loc-lon");
  const locTypeInput = document.getElementById("loc-type");
  const locCategoryInput = document.getElementById("loc-category");
  const locDescInput = document.getElementById("loc-desc");
  const locResetBtn = document.getElementById("loc-reset-btn");

  const pathForm = document.getElementById("path-form");
  const pathStartSelect = document.getElementById("path-start");
  const pathEndSelect = document.getElementById("path-end");
  const pathNameInput = document.getElementById("path-name");
  const pathDistInput = document.getElementById("path-dist");
  const pathStatusSelect = document.getElementById("path-status");
  const pathAccessibleCb = document.getElementById("path-accessible");

  const adminLocCount = document.getElementById("admin-loc-count");
  const adminPathCount = document.getElementById("admin-path-count");
  const adminLocationsList = document.getElementById("admin-locations-list");
  const adminPathsList = document.getElementById("admin-paths-list");

  // Initialize Leaflet Map
  CampusMap.init("campus-map");

  // ------------------------------------------------------------------
  // Tab Navigation
  // ------------------------------------------------------------------
  tabBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      switchTab(btn.dataset.tab);
    });
  });

  function switchTab(tabName) {
    tabBtns.forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
    tabPanels.forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
  }

  // ------------------------------------------------------------------
  // Data Loading
  // ------------------------------------------------------------------
  async function loadCampusData() {
    try {
      const [locRes, pathRes] = await Promise.all([
        fetch("/api/locations"),
        fetch("/api/paths"),
      ]);

      if (!locRes.ok || !pathRes.ok) {
        throw new Error("Failed to load campus map data from the server.");
      }

      const locData = await locRes.json();
      const pathData = await pathRes.json();

      state.locations = locData.locations || [];
      state.paths = pathData.paths || [];

      populateDropdowns();
      renderDirectory();
      renderAdminLists();

      CampusMap.drawNetwork(state.locations, state.paths);
      CampusMap.drawLocations(state.locations, handleMapQuickSelect);
    } catch (err) {
      showError(err.message || "Unable to connect to the navigation backend.");
    }
  }

  function populateDropdowns() {
    const prevStart = startSelect.value;
    const prevEnd = endSelect.value;

    const navigableLocations = state.locations.filter((loc) => loc.node_type !== "junction");

    [startSelect, endSelect].forEach((select, idx) => {
      select.innerHTML = `<option value="">-- Select ${
        idx === 0 ? "Starting Point" : "Destination"
      } --</option>`;
      navigableLocations.forEach((loc) => {
        const opt = document.createElement("option");
        opt.value = loc.id;
        opt.textContent = loc.name;
        select.appendChild(opt);
      });
    });

    if (prevStart) startSelect.value = prevStart;
    if (prevEnd) endSelect.value = prevEnd;

    // Admin path dropdowns include junctions so walkways can connect to junctions
    [pathStartSelect, pathEndSelect].forEach((select) => {
      select.innerHTML = "";
      state.locations.forEach((loc) => {
        const opt = document.createElement("option");
        opt.value = loc.id;
        opt.textContent = `${loc.name} (${loc.node_type})`;
        select.appendChild(opt);
      });
    });
  }

  function handleMapQuickSelect(role, locationId) {
    switchTab("navigate");
    if (role === "start") {
      startSelect.value = String(locationId);
    } else {
      endSelect.value = String(locationId);
    }
    hideError();
  }

  // ------------------------------------------------------------------
  // Building Search
  // ------------------------------------------------------------------
  searchInput.addEventListener("input", () => {
    const q = searchInput.value.trim().toLowerCase();
    if (!q) {
      searchResults.classList.add("hidden");
      searchResults.innerHTML = "";
      return;
    }

    const matches = state.locations
      .filter((loc) => loc.node_type !== "junction")
      .filter(
        (loc) =>
          loc.name.toLowerCase().includes(q) ||
          (loc.description || "").toLowerCase().includes(q) ||
          (loc.category || "").toLowerCase().includes(q)
      );

    searchResults.innerHTML = "";
    if (matches.length === 0) {
      searchResults.innerHTML = `<div class="search-item"><span>No matching campus building found.</span></div>`;
      searchResults.classList.remove("hidden");
      return;
    }

    matches.forEach((loc) => {
      const item = document.createElement("div");
      item.className = "search-item";

      const nameSpan = document.createElement("span");
      nameSpan.textContent = loc.name;
      nameSpan.style.fontWeight = "600";
      nameSpan.style.fontSize = "0.85rem";
      nameSpan.addEventListener("click", () => {
        CampusMap.focusLocation(loc.id);
        searchResults.classList.add("hidden");
      });

      const actions = document.createElement("div");
      actions.className = "search-item-actions";

      const startBtn = document.createElement("button");
      startBtn.type = "button";
      startBtn.className = "btn-small";
      startBtn.textContent = "Start";
      startBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        startSelect.value = String(loc.id);
        searchResults.classList.add("hidden");
        searchInput.value = "";
      });

      const endBtn = document.createElement("button");
      endBtn.type = "button";
      endBtn.className = "btn-small";
      endBtn.textContent = "Dest";
      endBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        endSelect.value = String(loc.id);
        searchResults.classList.add("hidden");
        searchInput.value = "";
      });

      actions.appendChild(startBtn);
      actions.appendChild(endBtn);
      item.appendChild(nameSpan);
      item.appendChild(actions);
      searchResults.appendChild(item);
    });

    searchResults.classList.remove("hidden");
  });

  document.addEventListener("click", (e) => {
    if (!searchInput.contains(e.target) && !searchResults.contains(e.target)) {
      searchResults.classList.add("hidden");
    }
  });

  // ------------------------------------------------------------------
  // Route Calculation
  // ------------------------------------------------------------------
  swapBtn.addEventListener("click", () => {
    const temp = startSelect.value;
    startSelect.value = endSelect.value;
    endSelect.value = temp;
  });

  findRouteBtn.addEventListener("click", requestShortestRoute);
  clearRouteBtn.addEventListener("click", clearActiveRoute);

  toggleAltBtn.addEventListener("click", () => {
    if (!state.currentRoute) return;
    state.showAlternativeOnMap = !state.showAlternativeOnMap;
    toggleAltBtn.textContent = state.showAlternativeOnMap ? "Hide Alt" : "Show on Map";
    CampusMap.drawRoute(state.currentRoute, state.currentAltRoute, state.showAlternativeOnMap);
  });

  async function requestShortestRoute() {
    hideError();

    const startId = startSelect.value;
    const endId = endSelect.value;

    if (!startId || !endId) {
      showError("Please select both a Starting Location and a Destination.");
      return;
    }

    findRouteBtn.disabled = true;
    findRouteBtn.textContent = "Calculating...";

    try {
      const res = await fetch("/api/route", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          start_id: Number(startId),
          end_id: Number(endId),
          algorithm: algorithmSelect.value,
          avoid_closed: avoidClosedCb.checked,
          accessible_only: accessibleOnlyCb.checked,
          include_alternative: true,
        }),
      });

      const data = await res.json();

      if (!res.ok || !data.found) {
        routeResults.classList.add("hidden");
        CampusMap.clearRoute(false);
        showError(data.error || "Could not find a walking route between these locations.");
        return;
      }

      state.currentRoute = data;
      state.currentAltRoute = data.alternative_route || null;
      state.showAlternativeOnMap = false;

      renderRouteResults(data);
      CampusMap.drawRoute(data, state.currentAltRoute, false);
    } catch (err) {
      showError("Network error while calculating route. Make sure the Flask server is running.");
    } finally {
      findRouteBtn.disabled = false;
      findRouteBtn.textContent = "Find Shortest Path";
    }
  }

  function renderRouteResults(data) {
    algoBadge.textContent = (data.algorithm || "dijkstra").toUpperCase();
    metricDistance.textContent = `${data.total_distance_meters} m`;
    metricTime.textContent = formatWalkTime(data.estimated_time_seconds);
    metricStops.textContent = `${data.locations.length}`;

    if (data.alternative_route && data.alternative_route.found) {
      const alt = data.alternative_route;
      const diff = (alt.total_distance_meters - data.total_distance_meters).toFixed(1);
      altRouteSummary.textContent = `${alt.total_distance_meters} m (+${diff} m longer, ~${formatWalkTime(
        alt.estimated_time_seconds
      )})`;
      toggleAltBtn.textContent = "Show on Map";
      altRouteBox.classList.remove("hidden");
    } else {
      altRouteBox.classList.add("hidden");
    }

    directionsList.innerHTML = "";
    if (data.start && data.destination && data.start.id === data.destination.id) {
      const li = document.createElement("li");
      li.textContent = `You are already at ${data.start.name} (0 m walk).`;
      directionsList.appendChild(li);
    } else {
      data.steps.forEach((step) => {
        const li = document.createElement("li");
        const accessTag = step.is_accessible ? "Accessible" : "Stairs";
        li.textContent = step.instruction;
        const meta = document.createElement("span");
        meta.className = "step-meta";
        meta.textContent = `${step.distance_meters} m • ${accessTag}`;
        li.appendChild(meta);
        directionsList.appendChild(li);
      });
    }

    routeResults.classList.remove("hidden");
  }

  function clearActiveRoute() {
    startSelect.value = "";
    endSelect.value = "";
    state.currentRoute = null;
    state.currentAltRoute = null;
    state.showAlternativeOnMap = false;
    routeResults.classList.add("hidden");
    hideError();
    CampusMap.clearRoute(true);
  }

  function formatWalkTime(seconds) {
    if (!seconds || seconds <= 0) return "0 sec";
    if (seconds < 60) return `${seconds} sec`;
    const mins = Math.floor(seconds / 60);
    const rem = seconds % 60;
    return rem > 0 ? `${mins}m ${rem}s` : `${mins} min`;
  }

  function showError(msg) {
    errorBanner.textContent = msg;
    errorBanner.classList.remove("hidden");
  }

  function hideError() {
    errorBanner.classList.add("hidden");
    errorBanner.textContent = "";
  }

  // ------------------------------------------------------------------
  // Buildings Directory Tab
  // ------------------------------------------------------------------
  directoryFilter.addEventListener("input", renderDirectory);

  function renderDirectory() {
    const q = directoryFilter.value.trim().toLowerCase();
    const buildings = state.locations
      .filter((loc) => loc.node_type !== "junction")
      .filter(
        (loc) =>
          !q ||
          loc.name.toLowerCase().includes(q) ||
          (loc.description || "").toLowerCase().includes(q) ||
          (loc.facilities || "").toLowerCase().includes(q)
      );

    directoryList.innerHTML = "";
    if (buildings.length === 0) {
      directoryList.innerHTML = `<p class="helper-text">No buildings match your filter.</p>`;
      return;
    }

    buildings.forEach((b) => {
      const card = document.createElement("div");
      card.className = "directory-item";

      const title = document.createElement("h4");
      title.textContent = `${b.name} (${b.category || b.node_type})`;

      const desc = document.createElement("p");
      desc.textContent = `${b.description} Hours: ${b.opening_hours || "N/A"}`;

      const actions = document.createElement("div");
      actions.className = "item-actions";

      const locateBtn = document.createElement("button");
      locateBtn.type = "button";
      locateBtn.className = "btn-small";
      locateBtn.textContent = "Show on Map";
      locateBtn.addEventListener("click", () => CampusMap.focusLocation(b.id));

      const startBtn = document.createElement("button");
      startBtn.type = "button";
      startBtn.className = "btn-small";
      startBtn.textContent = "Set Start";
      startBtn.addEventListener("click", () => {
        startSelect.value = String(b.id);
        switchTab("navigate");
      });

      const destBtn = document.createElement("button");
      destBtn.type = "button";
      destBtn.className = "btn-small";
      destBtn.textContent = "Set Destination";
      destBtn.addEventListener("click", () => {
        endSelect.value = String(b.id);
        switchTab("navigate");
      });

      actions.append(locateBtn, startBtn, destBtn);
      card.append(title, desc, actions);
      directoryList.appendChild(card);
    });
  }

  // ------------------------------------------------------------------
  // Admin Dashboard (Locations & Paths CRUD)
  // ------------------------------------------------------------------
  function showAdminMessage(msg, isError = false) {
    adminFeedback.textContent = msg;
    adminFeedback.className = isError ? "alert-error" : "alert-info";
    adminFeedback.classList.remove("hidden");
  }

  locResetBtn.addEventListener("click", resetLocationForm);

  function resetLocationForm() {
    locIdInput.value = "";
    locationForm.reset();
    locCategoryInput.value = "Academic";
  }

  locationForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const editingId = locIdInput.value;

    const payload = {
      name: locNameInput.value.trim(),
      latitude: Number(locLatInput.value),
      longitude: Number(locLonInput.value),
      node_type: locTypeInput.value,
      category: locCategoryInput.value.trim() || "Academic",
      description: locDescInput.value.trim(),
    };

    try {
      const url = editingId ? `/api/locations/${editingId}` : "/api/locations";
      const method = editingId ? "PUT" : "POST";
      const res = await fetch(url, {
        method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        showAdminMessage(data.error || "Failed to save location.", true);
        return;
      }
      showAdminMessage(data.message || "Location saved.");
      resetLocationForm();
      await loadCampusData();
    } catch {
      showAdminMessage("Server error while saving location.", true);
    }
  });

  pathForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      start_location_id: Number(pathStartSelect.value),
      end_location_id: Number(pathEndSelect.value),
      path_name: pathNameInput.value.trim() || "Campus Walkway",
      distance_meters: pathDistInput.value ? Number(pathDistInput.value) : null,
      status: pathStatusSelect.value,
      is_accessible: pathAccessibleCb.checked,
    };

    try {
      const res = await fetch("/api/paths", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) {
        showAdminMessage(data.error || "Failed to add walkway.", true);
        return;
      }
      showAdminMessage(data.message || "Walking path added.");
      pathForm.reset();
      pathAccessibleCb.checked = true;
      await loadCampusData();
    } catch {
      showAdminMessage("Server error while adding walkway.", true);
    }
  });

  function renderAdminLists() {
    adminLocCount.textContent = String(state.locations.length);
    adminPathCount.textContent = String(state.paths.length);

    adminLocationsList.innerHTML = "";
    state.locations.forEach((loc) => {
      const item = document.createElement("div");
      item.className = "admin-item";

      const title = document.createElement("h4");
      title.textContent = `${loc.name} [${loc.node_type}]`;

      const coords = document.createElement("p");
      coords.textContent = `Lat: ${loc.latitude}, Lon: ${loc.longitude}`;

      const actions = document.createElement("div");
      actions.className = "item-actions";

      const editBtn = document.createElement("button");
      editBtn.type = "button";
      editBtn.className = "btn-small";
      editBtn.textContent = "Edit";
      editBtn.addEventListener("click", () => {
        locIdInput.value = String(loc.id);
        locNameInput.value = loc.name;
        locLatInput.value = loc.latitude;
        locLonInput.value = loc.longitude;
        locTypeInput.value = loc.node_type;
        locCategoryInput.value = loc.category || "Academic";
        locDescInput.value = loc.description;
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn-danger";
      delBtn.textContent = "Delete";
      delBtn.addEventListener("click", async () => {
        const res = await fetch(`/api/locations/${loc.id}`, { method: "DELETE" });
        const data = await res.json();
        if (res.ok) {
          showAdminMessage(data.message);
          await loadCampusData();
        } else {
          showAdminMessage(data.error || "Delete failed.", true);
        }
      });

      actions.append(editBtn, delBtn);
      item.append(title, coords, actions);
      adminLocationsList.appendChild(item);
    });

    adminPathsList.innerHTML = "";
    state.paths.forEach((p) => {
      const item = document.createElement("div");
      item.className = "admin-item";

      const title = document.createElement("h4");
      title.textContent = `${p.start_name} ↔ ${p.end_name}`;

      const info = document.createElement("p");
      info.textContent = `${p.path_name} • ${p.distance_meters} m • Status: ${p.status.toUpperCase()} • ${
        p.is_accessible ? "Accessible" : "Stairs"
      }`;

      const actions = document.createElement("div");
      actions.className = "item-actions";

      const toggleStatusBtn = document.createElement("button");
      toggleStatusBtn.type = "button";
      toggleStatusBtn.className = "btn-small";
      toggleStatusBtn.textContent = p.status === "open" ? "Close Path" : "Reopen Path";
      toggleStatusBtn.addEventListener("click", async () => {
        const nextStatus = p.status === "open" ? "closed" : "open";
        const res = await fetch(`/api/paths/${p.id}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status: nextStatus }),
        });
        if (res.ok) {
          showAdminMessage(`Path '${p.path_name}' is now ${nextStatus}.`);
          await loadCampusData();
        }
      });

      const toggleAccessBtn = document.createElement("button");
      toggleAccessBtn.type = "button";
      toggleAccessBtn.className = "btn-small";
      toggleAccessBtn.textContent = p.is_accessible ? "Mark Stairs" : "Mark Accessible";
      toggleAccessBtn.addEventListener("click", async () => {
        const res = await fetch(`/api/paths/${p.id}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ is_accessible: p.is_accessible ? 0 : 1 }),
        });
        if (res.ok) {
          showAdminMessage(`Updated accessibility for '${p.path_name}'.`);
          await loadCampusData();
        }
      });

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn-danger";
      delBtn.textContent = "Delete";
      delBtn.addEventListener("click", async () => {
        const res = await fetch(`/api/paths/${p.id}`, { method: "DELETE" });
        if (res.ok) {
          showAdminMessage(`Deleted walkway '${p.path_name}'.`);
          await loadCampusData();
        }
      });

      actions.append(toggleStatusBtn, toggleAccessBtn, delBtn);
      item.append(title, info, actions);
      adminPathsList.appendChild(item);
    });
  }

  // Initial load
  loadCampusData();
});

