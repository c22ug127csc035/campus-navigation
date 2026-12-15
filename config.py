"""Central configuration for the Campus Shortest Path Navigation System."""

import os

# Resolve project root directory: .../campus navigation/
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Directory and file paths
DATABASE_DIR = os.path.join(BASE_DIR, "database")
DATABASE_PATH = os.path.join(DATABASE_DIR, "campus.db")
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")

# Navigation parameters
# Average campus pedestrian walking speed: ~1.4 m/s (~5 km/h)
WALKING_SPEED_MPS = 1.4

# Local Flask server defaults
SERVER_HOST = os.environ.get("CAMPUS_NAV_HOST", "127.0.0.1")
SERVER_PORT = int(os.environ.get("CAMPUS_NAV_PORT", "5000"))

