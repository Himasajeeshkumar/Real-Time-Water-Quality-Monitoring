"""
Layer 3 & 4: Real-Time Stream Processor and ML Anomaly Detector.
Consumes telemetry events from Apache Kafka (with local fallback queue when Kafka is unavailable).
Maintains sliding window statistics (rolling averages, min/max),
performs real-time Random Forest predictions, detects threshold violations,
and persists all processed records to the Database (Layer 5).
Prevents duplicate ingestion across Kafka and fallback storage.
"""

import os
import json
import time
import socket
import collections
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
import numpy as np
import pandas as pd
import joblib

try:
    from kafka import KafkaConsumer
    KAFKA_AVAILABLE = True
except ImportError:
    KAFKA_AVAILABLE = False

import sys
sys.path.append(str(Path(__file__).resolve().parents[2]))
import config
from src.database.db_manager import DatabaseManager

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("SWaT_Stream_Processor")

FALLBACK_STREAM_PATH = config.BASE_DIR / ".stream_buffer.jsonl"


class SWaTStreamProcessor:
    """Consumes telemetry streams, runs ML inference, computes rolling metrics, and updates DB."""

    def __init__(self):
        self.db = DatabaseManager()
        self.db.init_database()

        # Load ML model once
        self.model_bundle = self._load_model()
        self.model = self.model_bundle["model"]
        self.feature_names = self.model_bundle["feature_names"]

        # Sliding window state for rolling statistics (size = config.ROLLING_WINDOW_SIZE)
        self.window_size = config.ROLLING_WINDOW_SIZE
        self.history = {
            "LIT101": collections.deque(maxlen=self.window_size),
            "FIT101": collections.deque(maxlen=self.window_size),
            "AIT202": collections.deque(maxlen=self.window_size),
            "DPIT301": collections.deque(maxlen=self.window_size),
            "PIT501": collections.deque(maxlen=self.window_size),
            "AIT501": collections.deque(maxlen=self.window_size),
        }
        self.recent_anomalies = collections.deque(maxlen=self.window_size)
        
        # ISA-18.2 Alarm Rationalization & Deduplication State
        self.active_alert_states: Dict[Tuple[str, str], Dict[str, Any]] = {}
        self.alert_cooldown_seconds: float = 15.0
        self.normal_streak: int = 0

        # Kafka Consumer state
        self.consumer: Optional[KafkaConsumer] = None
        self.is_kafka_connected = False
        self.active_transport = "Uninitialized"
        self._init_kafka_consumer()

    def _load_model(self) -> Dict[str, Any]:
        """Loads the serialized Random Forest model."""
        if not config.MODEL_PATH.exists():
            logger.warning(f"Trained model not found at {config.MODEL_PATH}. Running train.py...")
            from src.ml.train import train_and_evaluate
            train_and_evaluate()

        logger.info(f"Loading trained Random Forest model from {config.MODEL_PATH}...")
        bundle = joblib.load(config.MODEL_PATH)
        logger.info(
            f"Loaded ML model: {bundle.get('algorithm', 'RandomForest')} "
            f"v{bundle.get('version', '1.0')} (Features: {len(bundle.get('feature_names', []))})"
        )
        return bundle

    def _init_kafka_consumer(self) -> None:
        """Initializes Apache Kafka consumer with auto-reconnect."""
        if not KAFKA_AVAILABLE:
            self.is_kafka_connected = False
            self.active_transport = "FALLBACK_STREAM_BUFFER"
            logger.warning("kafka-python not installed. Active Transport: [FALLBACK_STREAM_BUFFER]")
            return

        # Fast socket probe to prevent consumer blocking on offline broker
        try:
            host = config.KAFKA_BOOTSTRAP_SERVERS.split(":")[0]
            port = int(config.KAFKA_BOOTSTRAP_SERVERS.split(":")[1])
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.5)
            reachable = (s.connect_ex((host, port)) == 0)
            s.close()
            if not reachable:
                self.is_kafka_connected = False
                self.consumer = None
                self.active_transport = "FALLBACK_STREAM_BUFFER"
                logger.info(f"Kafka broker offline at {host}:{port}. Active Transport: [FALLBACK_STREAM_BUFFER]")
                return
        except Exception:
            self.is_kafka_connected = False
            self.consumer = None
            self.active_transport = "FALLBACK_STREAM_BUFFER"
            return

        try:
            self.consumer = KafkaConsumer(
                config.KAFKA_TOPIC,
                bootstrap_servers=config.KAFKA_BOOTSTRAP_SERVERS,
                group_id=config.KAFKA_GROUP_ID,
                value_deserializer=lambda m: json.loads(m.decode("utf-8")),
                auto_offset_reset="latest",
                enable_auto_commit=True,
                consumer_timeout_ms=1000,
                request_timeout_ms=15000
            )
            self.is_kafka_connected = True
            self.active_transport = "KAFKA_BROKER"
            logger.info(
                f"Kafka Consumer connected to topic '{config.KAFKA_TOPIC}' on {config.KAFKA_BOOTSTRAP_SERVERS}. "
                f"Active Transport: [KAFKA_BROKER]"
            )
        except Exception as e:
            self.is_kafka_connected = False
            self.consumer = None
            self.active_transport = "FALLBACK_STREAM_BUFFER"
            logger.warning(
                f"Kafka consumer connection failed ({e}). "
                f"Active Transport: [FALLBACK_STREAM_BUFFER]"
            )

    def process_event(self, record: Dict[str, Any]) -> None:
        """Processes a single telemetry record through ML inference, metrics calculation, and DB write."""
        timestamp = record.get("timestamp", "")

        def _to_float(v):
            if v is not None and str(v).strip() != "" and str(v).strip().lower() not in ("none", "nan"):
                try:
                    return float(v)
                except (ValueError, TypeError):
                    return None
            return None

        # 1. Update sliding window history (ignoring missing readings)
        for sensor in self.history:
            val = _to_float(record.get(sensor))
            if val is not None:
                self.history[sensor].append(val)

        # 2. Compute rolling statistics (leaving missing values as None rather than fabricating 0.0)
        metrics = {
            "timestamp_raw": timestamp,
            "lit101_val": _to_float(record.get("LIT101")),
            "lit101_roll_avg": float(np.mean(self.history["LIT101"])) if self.history["LIT101"] else None,
            "lit101_min": float(np.min(self.history["LIT101"])) if self.history["LIT101"] else None,
            "lit101_max": float(np.max(self.history["LIT101"])) if self.history["LIT101"] else None,
            "fit101_val": _to_float(record.get("FIT101")),
            "fit101_roll_avg": float(np.mean(self.history["FIT101"])) if self.history["FIT101"] else None,
            "ait202_ph_val": _to_float(record.get("AIT202")),
            "ait202_ph_roll_avg": float(np.mean(self.history["AIT202"])) if self.history["AIT202"] else None,
            "dpit301_val": _to_float(record.get("DPIT301")),
            "dpit301_roll_avg": float(np.mean(self.history["DPIT301"])) if self.history["DPIT301"] else None,
            "pit501_val": _to_float(record.get("PIT501")),
            "pit501_roll_avg": float(np.mean(self.history["PIT501"])) if self.history["PIT501"] else None,
            "ait501_val": _to_float(record.get("AIT501")),
            "ait501_roll_avg": float(np.mean(self.history["AIT501"])) if self.history["AIT501"] else None,
        }

        # 3. ML Inference (Random Forest)
        feature_vals = []
        for f in self.feature_names:
            fv = _to_float(record.get(f))
            if fv is None:
                # Use historical average for feature if known, else 0.0
                if f in self.history and self.history[f]:
                    fv = float(np.mean(self.history[f]))
                else:
                    fv = 0.0
            feature_vals.append(fv)

        feature_df = pd.DataFrame([feature_vals], columns=self.feature_names)
        
        t0 = time.perf_counter()
        pred_label_idx = int(self.model.predict(feature_df)[0])
        pred_proba = float(self.model.predict_proba(feature_df)[0, 1])
        latency_ms = (time.perf_counter() - t0) * 1000.0

        predicted_label = "Attack" if pred_label_idx == 1 else "Normal"
        
        # Ground truth evaluation: ONLY compare if ground truth is genuinely known
        gt_raw = record.get("ground_truth_label")
        gt_bin = record.get("ground_truth_binary")
        if gt_bin is not None and gt_bin in (0, 1):
            ground_truth_binary = int(gt_bin)
            ground_truth_label = "Attack" if ground_truth_binary == 1 else "Normal"
            is_correct = bool(pred_label_idx == ground_truth_binary)
        elif gt_raw is not None and str(gt_raw).strip() != "" and str(gt_raw).strip().lower() not in ("none", "nan", "unknown"):
            is_attack = "attack" in str(gt_raw).strip().lower()
            ground_truth_binary = 1 if is_attack else 0
            ground_truth_label = "Attack" if is_attack else "Normal"
            is_correct = bool(pred_label_idx == ground_truth_binary)
        else:
            ground_truth_label = "Unknown"
            ground_truth_binary = None
            is_correct = None

        self.recent_anomalies.append(pred_label_idx)
        active_anomaly_count = sum(self.recent_anomalies)
        metrics["active_anomaly_count"] = active_anomaly_count

        # Compute dynamic system health score based on meaningful conditions (0 - 100)
        # 1. Model attack confidence penalty (0-40%)
        model_penalty = pred_proba * 40.0
        # 2. Window anomaly frequency penalty (0-30%)
        freq_penalty = (active_anomaly_count / max(1, len(self.recent_anomalies))) * 30.0
        # 3. Physical process boundary violations (0-30%) - only evaluated when readings exist
        phys_penalty = 0.0
        lit101_v = metrics["lit101_val"]
        if lit101_v is not None and (lit101_v < 250.0 or lit101_v > 1050.0):
            phys_penalty += 15.0
        ait202_v = metrics["ait202_ph_val"]
        if ait202_v is not None and (ait202_v < 6.0 or ait202_v > 9.0):
            phys_penalty += 10.0
        pit501_v = metrics["pit501_val"]
        if pit501_v is not None and pit501_v > 280.0:
            phys_penalty += 10.0
        phys_penalty = min(30.0, phys_penalty)

        total_penalty = model_penalty + freq_penalty + phys_penalty
        health_score = max(5.0, min(100.0, 100.0 - total_penalty))
        metrics["system_health_score"] = round(health_score, 1)

        # Determine most anomalous sensor
        top_sensor = "None"
        max_dev = 0.0
        for sensor, hist in self.history.items():
            if len(hist) > 1:
                avg = np.mean(hist)
                std = np.std(hist) or 1.0
                curr = _to_float(record.get(sensor))
                if curr is not None:
                    dev = abs(curr - avg) / std
                    if dev > max_dev:
                        max_dev = dev
                        top_sensor = sensor

        # 4. Save to Database (Layer 5)
        reading_id = self.db.insert_sensor_reading(record)

        pred_record = {
            "reading_id": reading_id,
            "timestamp_raw": timestamp,
            "predicted_label": predicted_label,
            "predicted_binary": pred_label_idx,
            "anomaly_probability": pred_proba,
            "ground_truth_label": ground_truth_label,
            "ground_truth_binary": ground_truth_binary,
            "is_correct": is_correct,
            "top_contributing_sensor": top_sensor if pred_label_idx == 1 else "Normal",
            "inference_latency_ms": latency_ms
        }
        self.db.insert_ml_prediction(pred_record)
        self.db.insert_processed_metrics(metrics)

        # 5. Check and Trigger Anomaly Alerts with Rate-Limiting & Deduplication (ISA-18.2)
        now_ts = time.time()
        if pred_label_idx == 1 or pred_proba > 0.5:
            self.normal_streak = 0
            severity = "CRITICAL" if pred_proba > 0.85 else "WARNING"
            stage_map = {
                "LIT101": "P1", "FIT101": "P1", "AIT202": "P2", "AIT201": "P2",
                "DPIT301": "P3", "FIT401": "P4", "PIT501": "P5", "AIT501": "P5"
            }
            alert_stage = stage_map.get(top_sensor, "P1")
            alert_key = (top_sensor, alert_stage)
            
            # Check deduplication & cooldown
            existing = self.active_alert_states.get(alert_key)
            should_emit = False
            if existing is None:
                should_emit = True
            elif (now_ts - existing["time"]) >= self.alert_cooldown_seconds:
                should_emit = True
            elif severity == "CRITICAL" and existing["severity"] == "WARNING":
                # Severity escalation overrides cooldown
                should_emit = True

            if should_emit:
                curr_sensor_v = _to_float(record.get(top_sensor)) or 0.0
                thresh_v = _to_float(metrics.get(f"{top_sensor.lower()}_roll_avg")) or 0.0
                alert = {
                    "reading_id": reading_id,
                    "alert_level": severity,
                    "stage": alert_stage,
                    "sensor_name": top_sensor,
                    "current_value": curr_sensor_v,
                    "threshold_value": thresh_v,
                    "description": (
                        f"Cyber-physical anomaly detected with {pred_proba*100:.1f}% confidence. "
                        f"Sensor {top_sensor} exhibited extreme deviation ({max_dev:.2f} sigma) from baseline."
                    )
                }
                self.db.insert_anomaly_alert(alert)
                self.active_alert_states[alert_key] = {"time": now_ts, "severity": severity, "reading_id": reading_id}
                logger.warning(f"🚨 [ALERT - {severity}] {alert['description']}")
            else:
                logger.debug(f"Suppressed duplicate alert for {alert_key} within {self.alert_cooldown_seconds}s cooldown.")
        else:
            self.normal_streak += 1
            if self.normal_streak >= 5 and self.active_alert_states:
                # Clear active alarm states after sustained return to normal operations
                self.active_alert_states.clear()

        logger.info(
            f"[{self.active_transport}] Reading #{reading_id} | Time: {timestamp} | "
            f"Prediction: {predicted_label} (Conf: {pred_proba:.3f}, Latency: {latency_ms:.2f} ms) | "
            f"Health: {metrics['system_health_score']:.1f}% | Backend: {self.db.active_backend}"
        )

    def run(self):
        """Main streaming processor event loop."""
        logger.info(f"Starting SWaT Stream Processor | Active Transport: [{self.active_transport}]...")
        buffer_offset = 0

        # Safe stream buffer rotation
        if FALLBACK_STREAM_PATH.exists() and FALLBACK_STREAM_PATH.stat().st_size > 10 * 1024 * 1024:
            logger.info("Rotating oversized stream buffer...")
            try:
                with open(FALLBACK_STREAM_PATH, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                with open(FALLBACK_STREAM_PATH, "w", encoding="utf-8") as f:
                    f.writelines(lines[-1000:])
            except Exception as e:
                logger.error(f"Error rotating buffer: {e}")

        last_reconnect_attempt = time.time()

        try:
            while True:
                # Periodic Kafka reconnect check if currently on fallback
                now = time.time()
                if not self.is_kafka_connected and (now - last_reconnect_attempt) > 20:
                    last_reconnect_attempt = now
                    self._init_kafka_consumer()

                # Transport Branching: Strictly consume from Kafka OR Fallback Buffer, NEVER both simultaneously
                if self.is_kafka_connected and self.consumer:
                    # Native Kafka Transport
                    try:
                        records = self.consumer.poll(timeout_ms=500)
                        for topic_partition, msgs in records.items():
                            for msg in msgs:
                                self.process_event(msg.value)
                    except Exception as e:
                        logger.warning(f"Kafka consumer poll exception: {e}. Switching to fallback mode.")
                        self.is_kafka_connected = False
                        self.active_transport = "FALLBACK_STREAM_BUFFER"
                else:
                    # Fallback Stream Buffer Transport (ONLY when Kafka is unavailable)
                    if FALLBACK_STREAM_PATH.exists():
                        with open(FALLBACK_STREAM_PATH, "r", encoding="utf-8") as f:
                            f.seek(buffer_offset)
                            lines = f.readlines()
                            buffer_offset = f.tell()

                            for line in lines:
                                line = line.strip()
                                if line:
                                    try:
                                        record = json.loads(line)
                                        self.process_event(record)
                                    except Exception as err:
                                        logger.error(f"Error parsing record from stream buffer: {err}")

                time.sleep(0.1)
        except KeyboardInterrupt:
            logger.info("Stream Processor stopped by user.")
        finally:
            if self.consumer:
                self.consumer.close()


def main():
    processor = SWaTStreamProcessor()
    processor.run()


if __name__ == "__main__":
    main()
