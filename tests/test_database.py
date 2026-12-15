"""
Tests for Layer 5: Database Schema, Inserts, KPI Queries, and Backend Tracking.
"""

from pathlib import Path
import pytest
import sys
sys.path.append(str(Path(__file__).resolve().parents[1]))

import config
from src.database.db_manager import DatabaseManager


@pytest.fixture
def db():
    manager = DatabaseManager()
    manager.init_database()
    return manager


def test_database_backend_identification(db):
    """Verify active database backend is accurately reported."""
    info = db.get_backend_info()
    assert "backend" in info
    assert "is_mysql" in info
    assert "strict_mode" in info
    assert "database_name" in info
    assert len(info["backend"]) > 0


def test_insert_and_retrieve_reading(db):
    """Verify sensor reading insertion and querying across all 4 tables."""
    test_record = {
        "timestamp": "28/12/2015 10:29:14 AM",
        "ground_truth_label": "Attack",
        "FIT101": 2.45,
        "LIT101": 815.2,
        "AIT202": 8.41,
        "DPIT301": 19.7,
        "PIT501": 250.1,
        "AIT501": 7.8
    }
    reading_id = db.insert_sensor_reading(test_record)
    assert reading_id > 0

    readings = db.get_recent_sensor_readings(limit=5)
    assert len(readings) > 0
    assert readings[0]["id"] == reading_id
    assert readings[0]["ground_truth_label"] == "Attack"


def test_insert_and_retrieve_prediction(db):
    """Verify ML prediction insertion."""
    pred = {
        "reading_id": 1,
        "timestamp_raw": "28/12/2015 10:29:14 AM",
        "predicted_label": "Attack",
        "predicted_binary": 1,
        "anomaly_probability": 0.98,
        "ground_truth_label": "Attack",
        "ground_truth_binary": 1,
        "is_correct": True,
        "top_contributing_sensor": "AIT501",
        "inference_latency_ms": 32.5
    }
    pred_id = db.insert_ml_prediction(pred)
    assert pred_id > 0

    preds = db.get_recent_predictions(limit=5)
    assert len(preds) > 0
    assert preds[0]["id"] == pred_id


def test_insert_and_retrieve_metrics(db):
    """Verify processed rolling metrics insertion."""
    m = {
        "timestamp_raw": "28/12/2015 10:29:14 AM",
        "lit101_val": 815.2,
        "lit101_roll_avg": 810.0,
        "fit101_val": 2.45,
        "fit101_roll_avg": 2.40,
        "ait202_ph_val": 8.41,
        "ait202_ph_roll_avg": 8.35,
        "dpit301_val": 19.7,
        "dpit301_roll_avg": 19.5,
        "active_anomaly_count": 1,
        "system_health_score": 92.5
    }
    m_id = db.insert_processed_metrics(m)
    assert m_id > 0

    metrics_list = db.get_recent_metrics(limit=5)
    assert len(metrics_list) > 0


def test_kpi_summary_query(db):
    """Verify KPI aggregation calculation."""
    kpis = db.get_kpi_summary()
    assert "total_events" in kpis
    assert "normal_count" in kpis
    assert "attack_count" in kpis
    assert "live_accuracy_pct" in kpis
    assert "system_health_score" in kpis
    assert "active_backend" in kpis
    assert kpis["total_events"] > 0


def test_active_and_historical_alerts(db):
    """Verify distinction between active (unacknowledged) and historical alerts."""
    alert = {
        "reading_id": 1,
        "alert_level": "WARNING",
        "stage": "P2",
        "sensor_name": "AIT202",
        "current_value": 8.95,
        "threshold_value": 8.50,
        "description": "Chemical dosing pH exceeded upper threshold"
    }
    a_id = db.insert_anomaly_alert(alert)
    assert a_id > 0

    active = db.get_active_alerts(limit=5)
    hist = db.get_recent_alerts(limit=5)
    assert len(active) > 0
    assert len(hist) > 0
