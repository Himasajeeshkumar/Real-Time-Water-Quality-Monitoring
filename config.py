"""
Configuration module for Real-Time Water Quality Monitoring and Anomaly Detection.
Provides centralized path management, environment variable loading, and layer settings.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Base directory paths
BASE_DIR = Path(__file__).resolve().parent
DATASETS_DIR = BASE_DIR / "datasets"
MODELS_DIR = BASE_DIR / "models"
REPORTS_DIR = BASE_DIR / "reports"
SQL_DIR = BASE_DIR / "sql"
SCREENSHOTS_DIR = BASE_DIR / "screenshots"

# Ensure runtime directories exist
MODELS_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
SQL_DIR.mkdir(parents=True, exist_ok=True)

# Load environment variables
load_dotenv(BASE_DIR / ".env")

# Kafka Settings
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "swat_water_telemetry")
KAFKA_GROUP_ID = os.getenv("KAFKA_GROUP_ID", "swat_processor_group")

# MySQL Settings
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", 3306))
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "water_quality_analytics")

# Database Mode Controls
# When STRICT_MYSQL_MODE is true, connecting to SQLite fallback is disallowed
STRICT_MYSQL_MODE = os.getenv("STRICT_MYSQL_MODE", "false").lower() in ("true", "1", "yes")

# SQLite fallback path (for self-contained tests and evaluation when MySQL credentials are unset)
SQLITE_DB_PATH = BASE_DIR / "water_quality_analytics.db"
USE_SQLITE_FALLBACK = os.getenv("USE_SQLITE_FALLBACK", "true").lower() in ("true", "1", "yes")

# Model Settings
MODEL_PATH = MODELS_DIR / "swat_random_forest.joblib"
SCALER_PATH = MODELS_DIR / "swat_scaler.joblib"
METRICS_PATH = MODELS_DIR / "model_metrics.json"

# Streamlit & Processor Settings
ROLLING_WINDOW_SIZE = int(os.getenv("ROLLING_WINDOW_SIZE", 20))
DEFAULT_REPLAY_INTERVAL = float(os.getenv("REPLAY_INTERVAL", 1.0))

# SWaT Sensor Metadata (Six Physical Stages)
SWAT_STAGES = {
    "P1": {
        "name": "Raw Water Intake & Storage",
        "sensors": ["FIT101", "LIT101"],
        "actuators": ["MV101", "P101", "P102"],
        "description": "Inflow pump P101, motorized valve MV101, raw water level sensor LIT101, inflow meter FIT101"
    },
    "P2": {
        "name": "Chemical Dosing & Pre-treatment",
        "sensors": ["AIT201", "AIT202", "AIT203", "FIT201"],
        "actuators": ["MV201", "P201", "P202", "P203", "P204", "P205", "P206"],
        "description": "Chemical dosing: conductivity AIT201, pH sensor AIT202, ORP sensor AIT203, dosing pumps"
    },
    "P3": {
        "name": "Ultrafiltration (UF) Feed",
        "sensors": ["DPIT301", "FIT301", "LIT301"],
        "actuators": ["MV301", "MV302", "MV303", "MV304", "P301", "P302"],
        "description": "Ultrafiltration membrane differential pressure DPIT301, feed pumps P301/P302"
    },
    "P4": {
        "name": "Dechlorination & UV Disinfection",
        "sensors": ["AIT401", "AIT402", "FIT401", "LIT401"],
        "actuators": ["P401", "P402", "P403", "P404", "UV401"],
        "description": "UV dechlorinator UV401, chlorine sensors AIT401/AIT402, RO feed water level LIT401"
    },
    "P5": {
        "name": "Reverse Osmosis (RO) System",
        "sensors": ["AIT501", "AIT502", "AIT503", "AIT504", "FIT501", "FIT502", "FIT503", "FIT504", "PIT501", "PIT502", "PIT503"],
        "actuators": ["P501", "P502"],
        "description": "High pressure RO system: permeate & permeate conductivity, feed pressures PIT501-PIT503"
    },
    "P6": {
        "name": "Backwash & Clean-in-Place (CIP)",
        "sensors": ["FIT601"],
        "actuators": ["P601", "P602", "P603"],
        "description": "Backwash water pumping system for membrane cleaning"
    }
}

# Key telemetry features to monitor in dashboard charts
PRIMARY_MONITOR_SENSORS = [
    "LIT101",   # Stage 1 Water Level (mm)
    "FIT101",   # Stage 1 Flow In (m3/h)
    "AIT202",   # Stage 2 pH Value
    "AIT203",   # Stage 2 ORP / Oxidation-Reduction Potential (mV)
    "DPIT301",  # Stage 3 Differential Pressure (kPa)
    "FIT401",   # Stage 4 UV Flow
    "PIT501",   # Stage 5 RO Inlet Pressure (bar)
    "AIT501"    # Stage 5 RO Water Quality TDS / Conductivity
]

TARGET_COLUMN = "Normal/Attack"
TIMESTAMP_COLUMN = "Timestamp"
