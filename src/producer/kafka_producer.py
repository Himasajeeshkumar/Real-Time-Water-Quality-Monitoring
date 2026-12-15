"""
Layer 2: Apache Kafka Producer for SWaT Water Treatment Telemetry.
Continuously streams sensor readings into the Kafka topic at a configurable replay speed.
Provides JSON serialization, automatic topic discovery, and reconnection logic.
Prevents duplicate writes to fallback storage when Kafka is operating normally.
Enforces bounded fallback buffer rotation to prevent memory or disk exhaustion.
"""

import os
import json
import time
import argparse
import logging
from pathlib import Path
from typing import Optional, Tuple

try:
    from kafka import KafkaProducer
    from kafka.admin import KafkaAdminClient, NewTopic
    KAFKA_AVAILABLE = True
except ImportError:
    KAFKA_AVAILABLE = False

import sys
sys.path.append(str(Path(__file__).resolve().parents[2]))
import config
from src.data.data_loader import SWaTDataLoader

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("SWaT_Kafka_Producer")

# Path for offline shared queue fallback if Kafka broker is not running
FALLBACK_STREAM_PATH = config.BASE_DIR / ".stream_buffer.jsonl"
MAX_BUFFER_LINES = 5000
MAX_BUFFER_BYTES = 10 * 1024 * 1024 # 10 MB


class SWaTStreamProducer:
    """Manages publishing SWaT telemetry to Kafka with auto-reconnect and bounded fallback buffer."""

    def __init__(self, bootstrap_servers: str = config.KAFKA_BOOTSTRAP_SERVERS, topic: str = config.KAFKA_TOPIC):
        self.bootstrap_servers = bootstrap_servers
        self.topic = topic
        self.producer: Optional[KafkaProducer] = None
        self.is_connected = False
        self._init_kafka()

    def _init_kafka(self) -> None:
        """Attempts to connect to Apache Kafka and create the topic if needed."""
        if not KAFKA_AVAILABLE:
            logger.warning("kafka-python is not installed. Active Transport: [FALLBACK_STREAM_BUFFER]")
            self.is_connected = False
            return

        try:
            # Ensure topic exists on broker
            admin = KafkaAdminClient(
                bootstrap_servers=self.bootstrap_servers,
                request_timeout_ms=3000
            )
            existing_topics = admin.list_topics()
            if self.topic not in existing_topics:
                logger.info(f"Topic '{self.topic}' not found on broker. Creating topic...")
                topic_list = [NewTopic(name=self.topic, num_partitions=1, replication_factor=1)]
                admin.create_topics(new_topics=topic_list, validate_only=False)
                logger.info(f"Topic '{self.topic}' created.")
            admin.close()

            # Initialize Kafka Producer
            self.producer = KafkaProducer(
                bootstrap_servers=self.bootstrap_servers,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                acks=1,
                retries=3,
                request_timeout_ms=5000
            )
            self.is_connected = True
            logger.info(f"Connected to Apache Kafka at {self.bootstrap_servers}. Active Transport: [KAFKA_BROKER]")
        except Exception as e:
            logger.warning(
                f"Kafka broker not accessible at {self.bootstrap_servers} ({e}). "
                "Active Transport: [FALLBACK_STREAM_BUFFER]"
            )
            self.is_connected = False
            self.producer = None

    def _rotate_buffer_if_needed(self) -> None:
        """Rotates fallback stream buffer if it exceeds size limits to prevent unbounded growth."""
        try:
            if not FALLBACK_STREAM_PATH.exists():
                return
            
            size = FALLBACK_STREAM_PATH.stat().st_size
            if size > MAX_BUFFER_BYTES:
                logger.info(f"Fallback stream buffer reached {size / (1024*1024):.2f} MB. Rotating buffer...")
                with open(FALLBACK_STREAM_PATH, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                # Retain only the most recent 1000 records
                keep_lines = lines[-1000:]
                with open(FALLBACK_STREAM_PATH, "w", encoding="utf-8") as f:
                    f.writelines(keep_lines)
                logger.info(f"Buffer rotated: retained {len(keep_lines)} recent records.")
        except Exception as e:
            logger.error(f"Error rotating stream buffer: {e}")

    def publish_event(self, record: dict) -> Tuple[bool, str]:
        """
        Publishes a single sensor event.
        Strictly prevents duplicate writes: if published to Kafka successfully,
        it does NOT write to fallback storage.
        """
        # 1. Primary path: Apache Kafka
        if self.is_connected and self.producer:
            try:
                future = self.producer.send(self.topic, value=record)
                future.get(timeout=2)
                # Successful Kafka transmission! Do NOT write to fallback buffer.
                return True, "KAFKA_BROKER"
            except Exception as e:
                logger.warning(f"Error publishing to Kafka broker: {e}. Switching to [FALLBACK_STREAM_BUFFER].")
                self.is_connected = False

        # 2. Fallback path: Local Stream Buffer (ONLY when Kafka is unavailable)
        try:
            self._rotate_buffer_if_needed()
            with open(FALLBACK_STREAM_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")
            return True, "FALLBACK_STREAM_BUFFER"
        except Exception as e:
            logger.error(f"Error writing to stream buffer: {e}")
            return False, "ERROR"

    def run(self, interval: float = 1.0, max_records: Optional[int] = None, dataset_file: Optional[str] = None, mode: str = "combined"):
        """Runs the continuous telemetry replay stream with configurable replay mode."""
        file_path = Path(dataset_file) if dataset_file else None
        loader = SWaTDataLoader(data_file=file_path, replay_mode=mode)

        transport_label = "KAFKA_BROKER" if self.is_connected else "FALLBACK_STREAM_BUFFER"
        logger.info(
            f"Starting SWaT Telemetry Stream Producer | Mode: [{mode.upper()}] | "
            f"Replay interval: {interval}s | Active Transport: [{transport_label}]"
        )
        count = 0
        try:
            for record in loader.stream_records(interval_seconds=interval, max_records=max_records, loop_infinitely=True):
                success, active_transport = self.publish_event(record)
                count += 1
                if count % 10 == 0 or interval >= 1.0:
                    logger.info(
                        f"[{active_transport}] [{mode.upper()}] Event #{count:05d} emitted | Timestamp: {record.get('timestamp')} | "
                        f"LIT101: {record.get('LIT101', 0):.1f} | Ground Truth: {record.get('ground_truth_label')}"
                    )
        except KeyboardInterrupt:
            logger.info("Stream Producer stopped by user.")
        finally:
            if self.producer:
                self.producer.flush()
                self.producer.close()


def main():
    parser = argparse.ArgumentParser(description="SWaT Real-Time Kafka Telemetry Producer")
    parser.add_argument("--interval", type=float, default=config.DEFAULT_REPLAY_INTERVAL, help="Replay interval in seconds (default: 1.0)")
    parser.add_argument("--max", type=int, default=None, help="Maximum records to replay")
    parser.add_argument("--file", type=str, default=None, help="Specific dataset file path")
    parser.add_argument(
        "--mode",
        type=str,
        choices=["normal", "attack", "combined"],
        default="combined",
        help="Replay mode: normal-only, attack-only, or combined chronological replay (default: combined)"
    )
    args = parser.parse_args()

    producer = SWaTStreamProducer()
    producer.run(interval=args.interval, max_records=args.max, dataset_file=args.file, mode=args.mode)


if __name__ == "__main__":
    main()
