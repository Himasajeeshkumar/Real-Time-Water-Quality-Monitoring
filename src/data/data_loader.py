"""
Layer 1: Data Source and Loader Module for SWaT Dataset.
Handles schema normalization, timestamp parsing, sensor validation,
and configurable real-time telemetry streaming replay.
"""

import time
import logging
from pathlib import Path
from typing import Generator, Dict, Any, Tuple, Optional, List
import pandas as pd
import numpy as np

import sys
sys.path.append(str(Path(__file__).resolve().parents[2]))
import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("SWaTDataLoader")


class SWaTDataLoader:
    """Loads and validates SWaT water treatment system sensor readings."""

    def __init__(self, data_file: Optional[Path] = None, replay_mode: str = "combined"):
        """
        Initialize the loader.
        replay_mode can be 'normal', 'attack', or 'combined' (chronological).
        If data_file is specified, it overrides replay_mode.
        """
        self.replay_mode = str(replay_mode).strip().lower()
        if data_file is not None:
            self.data_file = Path(data_file)
        else:
            attack_path = config.DATASETS_DIR / "attack.csv"
            merged_path = config.DATASETS_DIR / "merged.csv"
            normal_path = config.DATASETS_DIR / "normal.csv"
            
            if self.replay_mode == "normal":
                if normal_path.exists():
                    self.data_file = normal_path
                else:
                    raise FileNotFoundError(f"normal.csv not found in {config.DATASETS_DIR}")
            elif self.replay_mode == "attack":
                if attack_path.exists():
                    self.data_file = attack_path
                else:
                    raise FileNotFoundError(f"attack.csv not found in {config.DATASETS_DIR}")
            else:
                # Combined chronological replay mode
                if merged_path.exists():
                    self.data_file = merged_path
                elif attack_path.exists():
                    self.data_file = attack_path
                elif normal_path.exists():
                    self.data_file = normal_path
                else:
                    raise FileNotFoundError(f"No SWaT dataset found in {config.DATASETS_DIR}")

        logger.info(f"Initialized SWaTDataLoader [Mode: {self.replay_mode}] using: {self.data_file}")
        self.feature_columns: List[str] = []
        self._inspect_header()

    def _inspect_header(self) -> None:
        """Inspect and sanitize column headers."""
        sample_df = pd.read_csv(self.data_file, nrows=2)
        sample_df.columns = [col.strip() for col in sample_df.columns]
        
        # Identify feature columns (exclude Timestamp and Target Label)
        exclude = [config.TIMESTAMP_COLUMN.strip(), config.TARGET_COLUMN.strip()]
        self.feature_columns = [c for c in sample_df.columns if c not in exclude]
        logger.info(f"Verified {len(self.feature_columns)} sensor/actuator features in dataset.")

    def load_dataset(self, nrows: Optional[int] = None) -> pd.DataFrame:
        """
        Loads the dataset into a pandas DataFrame with whitespace stripped
        and standardized data types.
        """
        logger.info(f"Loading data from {self.data_file.name} (nrows={nrows})...")
        df = pd.read_csv(self.data_file, nrows=nrows)
        # Strip all column names
        df.columns = [col.strip() for col in df.columns]

        # Standardize target label column
        if config.TARGET_COLUMN in df.columns:
            df[config.TARGET_COLUMN] = df[config.TARGET_COLUMN].astype(str).str.strip()
            # Map labels: 'Attack' -> 1, 'Normal' -> 0
            df["label_binary"] = df[config.TARGET_COLUMN].apply(
                lambda x: 1 if "attack" in x.lower() else 0
            )

        # Standardize timestamp
        if config.TIMESTAMP_COLUMN in df.columns:
            df[config.TIMESTAMP_COLUMN] = df[config.TIMESTAMP_COLUMN].astype(str).str.strip()
            df["parsed_timestamp"] = pd.to_datetime(
                df[config.TIMESTAMP_COLUMN],
                format="%d/%m/%Y %I:%M:%S %p",
                errors="coerce"
            )

        # Fill any missing numeric features with forward-fill or 0
        for col in self.feature_columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

        logger.info(f"Successfully loaded {len(df)} records.")
        return df

    def validate_reading(self, record: Dict[str, Any]) -> Tuple[bool, Dict[str, Any], Optional[str]]:
        """
        Validates an individual telemetry record:
        - Checks for required features
        - Ensures numeric conversion
        - Verifies plausible physical ranges
        """
        sanitized = {}
        error_msg = None

        try:
            for feature in self.feature_columns:
                val = record.get(feature)
                if val is None or val == "":
                    val = 0.0
                else:
                    val = float(val)

                # Basic physical boundary checks
                if "FIT" in feature and val < 0:  # Flow meter cannot be negative
                    val = 0.0
                elif "LIT" in feature and val < 0: # Tank level cannot be negative
                    val = 0.0
                elif "AIT202" in feature and (val < 0 or val > 14): # pH must be within 0-14
                    val = max(0.0, min(14.0, val))

                sanitized[feature] = val

            # Preserve metadata
            sanitized["timestamp"] = str(record.get(config.TIMESTAMP_COLUMN, record.get("Timestamp", ""))).strip()
            
            raw_label = record.get(config.TARGET_COLUMN, record.get("Normal/Attack"))
            if raw_label is not None and str(raw_label).strip() != "" and str(raw_label).strip().lower() not in ("nan", "none"):
                lbl_str = str(raw_label).strip()
                if "attack" in lbl_str.lower():
                    sanitized["ground_truth_label"] = "Attack"
                    sanitized["ground_truth_binary"] = 1
                elif "normal" in lbl_str.lower():
                    sanitized["ground_truth_label"] = "Normal"
                    sanitized["ground_truth_binary"] = 0
                else:
                    sanitized["ground_truth_label"] = "Unknown"
                    sanitized["ground_truth_binary"] = None
            else:
                # Deduce label from replay_mode if explicit
                if self.replay_mode == "attack":
                    sanitized["ground_truth_label"] = "Attack"
                    sanitized["ground_truth_binary"] = 1
                elif self.replay_mode == "normal":
                    sanitized["ground_truth_label"] = "Normal"
                    sanitized["ground_truth_binary"] = 0
                else:
                    sanitized["ground_truth_label"] = "Unknown"
                    sanitized["ground_truth_binary"] = None

            return True, sanitized, None
        except Exception as e:
            return False, record, str(e)

    def stream_records(
        self,
        interval_seconds: float = 1.0,
        max_records: Optional[int] = None,
        loop_infinitely: bool = False
    ) -> Generator[Dict[str, Any], None, None]:
        """
        Continuous configurable replay generator.
        Yields validated sensor telemetry records at controlled time intervals.
        """
        count = 0
        logger.info(
            f"Starting SWaT streaming replay (interval={interval_seconds}s, max={max_records}, loop={loop_infinitely})..."
        )

        while True:
            # Stream in chunks for memory efficiency
            chunk_size = 5000
            for chunk in pd.read_csv(self.data_file, chunksize=chunk_size):
                chunk.columns = [c.strip() for c in chunk.columns]
                
                for _, row in chunk.iterrows():
                    record = row.to_dict()
                    valid, clean_record, err = self.validate_reading(record)
                    if valid:
                        yield clean_record
                        count += 1
                        if max_records and count >= max_records:
                            logger.info(f"Reached max records limit ({max_records}). Stopping stream.")
                            return
                        if interval_seconds > 0:
                            time.sleep(interval_seconds)
                    else:
                        logger.warning(f"Skipping invalid record: {err}")

            if not loop_infinitely:
                break
            logger.info("Dataset replay completed. Looping back to start of dataset.")
