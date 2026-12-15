"""
Layer 2: Standalone Apache Kafka Consumer for SWaT Telemetry.
Subscribes to the Kafka topic, logs incoming sensor records,
and acts as a diagnostic tool for Kafka stream verification.
"""

import json
import logging
from pathlib import Path
from typing import Optional

try:
    from kafka import KafkaConsumer
    KAFKA_AVAILABLE = True
except ImportError:
    KAFKA_AVAILABLE = False

import sys
sys.path.append(str(Path(__file__).resolve().parents[2]))
import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("SWaT_Kafka_Consumer")


class SWaTStreamConsumer:
    """Consumes and inspects SWaT sensor events from Apache Kafka."""

    def __init__(self, bootstrap_servers: str = config.KAFKA_BOOTSTRAP_SERVERS, topic: str = config.KAFKA_TOPIC):
        self.bootstrap_servers = bootstrap_servers
        self.topic = topic
        self.consumer: Optional[KafkaConsumer] = None
        self._init_consumer()

    def _init_consumer(self) -> None:
        if not KAFKA_AVAILABLE:
            logger.error("kafka-python is not installed.")
            return

        try:
            self.consumer = KafkaConsumer(
                self.topic,
                bootstrap_servers=self.bootstrap_servers,
                group_id="swat_diagnostic_group",
                value_deserializer=lambda m: json.loads(m.decode("utf-8")),
                auto_offset_reset="latest",
                enable_auto_commit=True
            )
            logger.info(f"Connected to Kafka topic '{self.topic}' on {self.bootstrap_servers}")
        except Exception as e:
            logger.error(f"Failed to connect Kafka consumer: {e}")

    def listen(self, max_messages: Optional[int] = None):
        """Listens for and logs incoming stream records."""
        if not self.consumer:
            logger.warning("Consumer not connected. Exiting.")
            return

        logger.info("Listening for incoming SWaT sensor telemetry...")
        count = 0
        try:
            for message in self.consumer:
                record = message.value
                count += 1
                logger.info(
                    f"Received Msg #{count:05d} [Partition {message.partition}, Offset {message.offset}] | "
                    f"Timestamp: {record.get('timestamp')} | LIT101: {record.get('LIT101')} | "
                    f"Label: {record.get('ground_truth_label')}"
                )
                if max_messages and count >= max_messages:
                    break
        except KeyboardInterrupt:
            logger.info("Consumer stopped by user.")
        finally:
            self.consumer.close()


def main():
    consumer = SWaTStreamConsumer()
    consumer.listen()


if __name__ == "__main__":
    main()
