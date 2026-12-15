"""
Layer 5: Database Connection and Operations Manager.
Supports MySQL Server 8.0 with an optional SQLite development fallback.
Implements connection management, table initialization, and high-performance inserts and queries.
Provides STRICT_MYSQL_MODE to enforce MySQL usage without silent fallback during college demonstration.
"""

import sqlite3
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
import pymysql
from pymysql.cursors import DictCursor

import sys
sys.path.append(str(Path(__file__).resolve().parents[2]))
import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("DBManager")


class DatabaseManager:
    """Manages MySQL database connections, schemas, and queries with SQLite fallback."""

    def __init__(self):
        self.use_mysql = False
        self.active_backend = "Uninitialized"
        self._test_mysql_connection()

    def _test_mysql_connection(self) -> None:
        """Tests whether MySQL is reachable with configured credentials."""
        try:
            conn = pymysql.connect(
                host=config.MYSQL_HOST,
                port=config.MYSQL_PORT,
                user=config.MYSQL_USER,
                password=config.MYSQL_PASSWORD,
                connect_timeout=3
            )
            conn.close()
            self.use_mysql = True
            self.active_backend = f"MySQL 8.0 Server ({config.MYSQL_HOST}:{config.MYSQL_PORT})"
            logger.info(f"Connected to MySQL Server at {config.MYSQL_HOST}:{config.MYSQL_PORT} (Database: {config.MYSQL_DATABASE})")
        except Exception as e:
            if config.STRICT_MYSQL_MODE or not config.USE_SQLITE_FALLBACK:
                error_msg = (
                    f"MySQL connection failed: {e}. "
                    f"[STRICT_MYSQL_MODE={config.STRICT_MYSQL_MODE}, USE_SQLITE_FALLBACK={config.USE_SQLITE_FALLBACK}] "
                    f"SQLite fallback is disabled. Ensure MySQL server is running at {config.MYSQL_HOST}:{config.MYSQL_PORT} "
                    f"and valid credentials are set in .env."
                )
                logger.error(error_msg)
                raise RuntimeError(error_msg)
            else:
                self.use_mysql = False
                self.active_backend = f"SQLite Fallback ({config.SQLITE_DB_PATH.name})"
                logger.warning(
                    f"MySQL connection unavailable ({e}). "
                    f"Active Storage Backend: {self.active_backend}. "
                    f"To use MySQL, start MySQL80 service and configure credentials in .env."
                )

    def get_backend_info(self) -> Dict[str, Any]:
        """Returns details about the active database engine."""
        return {
            "backend": self.active_backend,
            "is_mysql": self.use_mysql,
            "strict_mode": config.STRICT_MYSQL_MODE,
            "database_name": config.MYSQL_DATABASE if self.use_mysql else str(config.SQLITE_DB_PATH)
        }

    def get_connection(self):
        """Returns an active database connection (MySQL or SQLite)."""
        if self.use_mysql:
            return pymysql.connect(
                host=config.MYSQL_HOST,
                port=config.MYSQL_PORT,
                user=config.MYSQL_USER,
                password=config.MYSQL_PASSWORD,
                database=config.MYSQL_DATABASE,
                cursorclass=DictCursor,
                autocommit=True
            )
        else:
            conn = sqlite3.connect(str(config.SQLITE_DB_PATH), timeout=10)
            conn.row_factory = sqlite3.Row
            return conn

    def init_database(self) -> None:
        """Creates the required tables if they do not already exist."""
        if self.use_mysql:
            self._init_mysql_database()
        else:
            self._init_sqlite_database()

    def _init_mysql_database(self) -> None:
        """Creates MySQL database and tables from schema."""
        try:
            # Connect without database first to create database
            conn = pymysql.connect(
                host=config.MYSQL_HOST,
                port=config.MYSQL_PORT,
                user=config.MYSQL_USER,
                password=config.MYSQL_PASSWORD,
                autocommit=True
            )
            with conn.cursor() as cur:
                cur.execute(f"CREATE DATABASE IF NOT EXISTS `{config.MYSQL_DATABASE}`;")
            conn.close()

            # Execute schema statements
            schema_file = config.SQL_DIR / "schema.sql"
            with open(schema_file, "r") as f:
                sql_script = f.read()

            conn = self.get_connection()
            with conn.cursor() as cur:
                statements = [stmt.strip() for stmt in sql_script.split(";") if stmt.strip()]
                for stmt in statements:
                    cur.execute(stmt)
            conn.close()
            logger.info(f"MySQL database '{config.MYSQL_DATABASE}' and tables successfully initialized.")
        except Exception as e:
            if config.STRICT_MYSQL_MODE or not config.USE_SQLITE_FALLBACK:
                raise RuntimeError(f"Failed to initialize MySQL schema [STRICT_MYSQL_MODE={config.STRICT_MYSQL_MODE}, USE_SQLITE_FALLBACK={config.USE_SQLITE_FALLBACK}]: {e}")
            logger.error(f"Failed to initialize MySQL schema: {e}")
            logger.info("Falling back to SQLite database...")
            self.use_mysql = False
            self.active_backend = f"SQLite Fallback ({config.SQLITE_DB_PATH.name})"
            self._init_sqlite_database()

    def _init_sqlite_database(self) -> None:
        """Creates equivalent SQLite schema."""
        conn = sqlite3.connect(str(config.SQLITE_DB_PATH))
        cur = conn.cursor()

        cur.execute("""
        CREATE TABLE IF NOT EXISTS sensor_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp_raw TEXT,
            recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            ground_truth_label TEXT DEFAULT 'Normal',
            FIT101 REAL, LIT101 REAL, MV101 INTEGER, P101 INTEGER, P102 INTEGER,
            AIT201 REAL, AIT202 REAL, AIT203 REAL, FIT201 REAL, MV201 INTEGER,
            P201 INTEGER, P202 INTEGER, P203 INTEGER, P204 INTEGER, P205 INTEGER, P206 INTEGER,
            DPIT301 REAL, FIT301 REAL, LIT301 REAL, MV301 INTEGER, MV302 INTEGER,
            MV303 INTEGER, MV304 INTEGER, P301 INTEGER, P302 INTEGER,
            AIT401 REAL, AIT402 REAL, FIT401 REAL, LIT401 REAL,
            P401 INTEGER, P402 INTEGER, P403 INTEGER, P404 INTEGER, UV401 INTEGER,
            AIT501 REAL, AIT502 REAL, AIT503 REAL, AIT504 REAL,
            FIT501 REAL, FIT502 REAL, FIT503 REAL, FIT504 REAL,
            P501 INTEGER, P502 INTEGER, PIT501 REAL, PIT502 REAL, PIT503 REAL,
            FIT601 REAL, P601 INTEGER, P602 INTEGER, P603 INTEGER
        );
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS ml_predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reading_id INTEGER,
            timestamp_raw TEXT,
            predicted_label TEXT NOT NULL,
            predicted_binary INTEGER NOT NULL,
            anomaly_probability REAL NOT NULL,
            ground_truth_label TEXT NOT NULL,
            ground_truth_binary INTEGER NOT NULL,
            is_correct INTEGER NOT NULL,
            top_contributing_sensor TEXT,
            inference_latency_ms REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS processed_metrics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp_raw TEXT,
            lit101_val REAL, lit101_roll_avg REAL, lit101_min REAL, lit101_max REAL,
            fit101_val REAL, fit101_roll_avg REAL,
            ait202_ph_val REAL, ait202_ph_roll_avg REAL,
            dpit301_val REAL, dpit301_roll_avg REAL,
            pit501_val REAL, pit501_roll_avg REAL,
            ait501_val REAL, ait501_roll_avg REAL,
            active_anomaly_count INTEGER DEFAULT 0,
            system_health_score REAL DEFAULT 100.0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS anomaly_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reading_id INTEGER,
            alert_level TEXT NOT NULL,
            stage TEXT NOT NULL,
            sensor_name TEXT NOT NULL,
            current_value REAL NOT NULL,
            threshold_value REAL,
            description TEXT NOT NULL,
            is_acknowledged INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

        conn.commit()
        conn.close()
        logger.info(f"SQLite database initialized at {config.SQLITE_DB_PATH}")

    def insert_sensor_reading(self, record: Dict[str, Any]) -> int:
        """Inserts a raw sensor telemetry record and returns the inserted ID."""
        conn = self.get_connection()
        cur = conn.cursor()
        
        cols = ["timestamp_raw", "ground_truth_label"]
        vals = [record.get("timestamp", ""), record.get("ground_truth_label", "Normal")]
        
        all_sensors = [
            "FIT101", "LIT101", "MV101", "P101", "P102",
            "AIT201", "AIT202", "AIT203", "FIT201", "MV201", "P201", "P202", "P203", "P204", "P205", "P206",
            "DPIT301", "FIT301", "LIT301", "MV301", "MV302", "MV303", "MV304", "P301", "P302",
            "AIT401", "AIT402", "FIT401", "LIT401", "P401", "P402", "P403", "P404", "UV401",
            "AIT501", "AIT502", "AIT503", "AIT504", "FIT501", "FIT502", "FIT503", "FIT504", "P501", "P502", "PIT501", "PIT502", "PIT503",
            "FIT601", "P601", "P602", "P603"
        ]
        
        for s in all_sensors:
            cols.append(s)
            vals.append(record.get(s, 0.0))

        ph = "%s" if self.use_mysql else "?"
        query = f"INSERT INTO sensor_readings ({', '.join(cols)}) VALUES ({', '.join([ph]*len(vals))})"
        
        cur.execute(query, tuple(vals))
        reading_id = cur.lastrowid
        conn.commit() if not self.use_mysql else None
        conn.close()
        return reading_id

    def insert_ml_prediction(self, pred: Dict[str, Any]) -> int:
        """Inserts an ML prediction result, supporting NULL when ground truth is unavailable."""
        conn = self.get_connection()
        cur = conn.cursor()
        
        cols = [
            "reading_id", "timestamp_raw", "predicted_label", "predicted_binary",
            "anomaly_probability", "ground_truth_label", "ground_truth_binary",
            "is_correct", "top_contributing_sensor", "inference_latency_ms"
        ]
        
        gt_bin = pred.get("ground_truth_binary")
        if gt_bin not in (0, 1):
            gt_bin = None
            
        is_corr = pred.get("is_correct")
        if is_corr is True:
            corr_val = 1
        elif is_corr is False:
            corr_val = 0
        else:
            corr_val = None

        vals = [
            pred.get("reading_id"),
            pred.get("timestamp_raw", ""),
            pred.get("predicted_label", "Normal"),
            pred.get("predicted_binary", 0),
            pred.get("anomaly_probability", 0.0),
            pred.get("ground_truth_label", "Unknown"),
            gt_bin,
            corr_val,
            pred.get("top_contributing_sensor", "None"),
            pred.get("inference_latency_ms", 0.0)
        ]

        ph = "%s" if self.use_mysql else "?"
        query = f"INSERT INTO ml_predictions ({', '.join(cols)}) VALUES ({', '.join([ph]*len(vals))})"
        cur.execute(query, tuple(vals))
        pred_id = cur.lastrowid
        conn.commit() if not self.use_mysql else None
        conn.close()
        return pred_id

    def insert_processed_metrics(self, m: Dict[str, Any]) -> int:
        """Inserts rolling statistical metrics. Preserves NULLs for missing values rather than fabricating 0.0."""
        conn = self.get_connection()
        cur = conn.cursor()
        
        cols = [
            "timestamp_raw", "lit101_val", "lit101_roll_avg", "lit101_min", "lit101_max",
            "fit101_val", "fit101_roll_avg", "ait202_ph_val", "ait202_ph_roll_avg",
            "dpit301_val", "dpit301_roll_avg", "pit501_val", "pit501_roll_avg",
            "ait501_val", "ait501_roll_avg", "active_anomaly_count", "system_health_score"
        ]
        vals = [
            m.get("timestamp_raw", ""),
            m.get("lit101_val"),
            m.get("lit101_roll_avg"),
            m.get("lit101_min"),
            m.get("lit101_max"),
            m.get("fit101_val"),
            m.get("fit101_roll_avg"),
            m.get("ait202_ph_val"),
            m.get("ait202_ph_roll_avg"),
            m.get("dpit301_val"),
            m.get("dpit301_roll_avg"),
            m.get("pit501_val"),
            m.get("pit501_roll_avg"),
            m.get("ait501_val"),
            m.get("ait501_roll_avg"),
            m.get("active_anomaly_count", 0),
            m.get("system_health_score", 100.0)
        ]

        ph = "%s" if self.use_mysql else "?"
        query = f"INSERT INTO processed_metrics ({', '.join(cols)}) VALUES ({', '.join([ph]*len(vals))})"
        cur.execute(query, tuple(vals))
        metrics_id = cur.lastrowid
        conn.commit() if not self.use_mysql else None
        conn.close()
        return metrics_id

    def insert_anomaly_alert(self, alert: Dict[str, Any]) -> int:
        """Inserts an anomaly alert event."""
        conn = self.get_connection()
        cur = conn.cursor()
        
        cols = [
            "reading_id", "alert_level", "stage", "sensor_name",
            "current_value", "threshold_value", "description"
        ]
        vals = [
            alert.get("reading_id"),
            alert.get("alert_level", "WARNING"),
            alert.get("stage", "P1"),
            alert.get("sensor_name", "UNKNOWN"),
            alert.get("current_value", 0.0),
            alert.get("threshold_value", 0.0),
            alert.get("description", "")
        ]

        ph = "%s" if self.use_mysql else "?"
        query = f"INSERT INTO anomaly_alerts ({', '.join(cols)}) VALUES ({', '.join([ph]*len(vals))})"
        cur.execute(query, tuple(vals))
        alert_id = cur.lastrowid
        conn.commit() if not self.use_mysql else None
        conn.close()
        return alert_id

    def get_recent_sensor_readings(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Queries recent raw sensor telemetry."""
        conn = self.get_connection()
        cur = conn.cursor()
        query = f"SELECT * FROM sensor_readings ORDER BY id DESC LIMIT {limit}"
        cur.execute(query)
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_recent_metrics(self, limit: int = 60) -> List[Dict[str, Any]]:
        """Queries recent rolling trend metrics in chronological order."""
        conn = self.get_connection()
        cur = conn.cursor()
        query = f"SELECT * FROM processed_metrics ORDER BY id DESC LIMIT {limit}"
        cur.execute(query)
        rows = cur.fetchall()
        conn.close()
        res = [dict(r) for r in rows]
        res.reverse()
        return res

    def get_recent_predictions(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Queries recent predictions."""
        conn = self.get_connection()
        cur = conn.cursor()
        query = f"SELECT * FROM ml_predictions ORDER BY id DESC LIMIT {limit}"
        cur.execute(query)
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_recent_alerts(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Queries historical anomaly alerts in reverse chronological order."""
        conn = self.get_connection()
        cur = conn.cursor()
        query = f"SELECT * FROM anomaly_alerts ORDER BY id DESC LIMIT {limit}"
        cur.execute(query)
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_active_alerts(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Queries currently active (unacknowledged) anomaly alerts."""
        conn = self.get_connection()
        cur = conn.cursor()
        query = f"SELECT * FROM anomaly_alerts WHERE is_acknowledged = FALSE ORDER BY id DESC LIMIT {limit}"
        cur.execute(query)
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_kpi_summary(self) -> Dict[str, Any]:
        """Calculates authentic telemetry, prediction, and alarm KPIs for the dashboard."""
        conn = self.get_connection()
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) as total_events FROM sensor_readings")
        total_events = cur.fetchone()["total_events"] or 0

        cur.execute("SELECT COUNT(*) as normal_count FROM ml_predictions WHERE predicted_binary = 0")
        normal_count = cur.fetchone()["normal_count"] or 0

        cur.execute("SELECT COUNT(*) as attack_count FROM ml_predictions WHERE predicted_binary = 1")
        attack_count = cur.fetchone()["attack_count"] or 0

        cur.execute("SELECT COUNT(*) as total_alerts FROM anomaly_alerts")
        total_alert_count = cur.fetchone()["total_alerts"] or 0

        cur.execute("SELECT COUNT(*) as active_alerts FROM anomaly_alerts WHERE is_acknowledged = FALSE")
        active_alert_count = cur.fetchone()["active_alerts"] or 0

        cur.execute("SELECT AVG(inference_latency_ms) as avg_latency FROM ml_predictions")
        avg_latency_row = cur.fetchone()
        avg_latency = avg_latency_row["avg_latency"] if avg_latency_row and avg_latency_row["avg_latency"] is not None else 0.0

        # Evaluate Live Stream Accuracy ONLY against events that possess valid ground truth
        cur.execute("""
            SELECT 
                COUNT(CASE WHEN is_correct IS NOT NULL THEN 1 END) as evaluated_count,
                AVG(CASE WHEN is_correct IS NOT NULL THEN is_correct END) as live_acc
            FROM ml_predictions
        """)
        acc_row = cur.fetchone()
        if acc_row and acc_row["evaluated_count"] and acc_row["evaluated_count"] > 0 and acc_row["live_acc"] is not None:
            live_acc = round(float(acc_row["live_acc"]) * 100.0, 2)
            evaluated_count = int(acc_row["evaluated_count"])
        else:
            live_acc = None
            evaluated_count = 0

        cur.execute("SELECT system_health_score FROM processed_metrics ORDER BY id DESC LIMIT 1")
        health_row = cur.fetchone()
        health_score = health_row["system_health_score"] if (health_row and health_row["system_health_score"] is not None) else 100.0

        conn.close()

        return {
            "total_events": total_events,
            "normal_count": normal_count,
            "attack_count": attack_count,
            "alert_count": active_alert_count,
            "active_alert_count": active_alert_count,
            "total_alert_count": total_alert_count,
            "avg_latency_ms": round(float(avg_latency), 2),
            "live_accuracy_pct": live_acc,
            "evaluated_count": evaluated_count,
            "system_health_score": round(float(health_score), 1),
            "active_backend": self.active_backend,
            "is_mysql": self.use_mysql
        }
