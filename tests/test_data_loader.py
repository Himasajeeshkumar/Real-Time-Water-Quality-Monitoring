"""
Tests for Layer 1: Data Loader and Replay Mechanism.
"""

from pathlib import Path
import pytest
import sys
sys.path.append(str(Path(__file__).resolve().parents[1]))

import config
from src.data.data_loader import SWaTDataLoader


def test_loader_initialization():
    """Verify loader initializes and discovers 51 physical sensor features."""
    loader = SWaTDataLoader()
    assert len(loader.feature_columns) == 51
    assert "FIT101" in loader.feature_columns
    assert "LIT101" in loader.feature_columns
    assert "AIT202" in loader.feature_columns
    assert "Timestamp" not in loader.feature_columns
    assert "Normal/Attack" not in loader.feature_columns


def test_load_dataset_sample():
    """Verify loading and cleaning of records."""
    loader = SWaTDataLoader()
    df = loader.load_dataset(nrows=50)
    assert len(df) == 50
    assert "label_binary" in df.columns
    assert "parsed_timestamp" in df.columns


def test_validate_reading():
    """Verify data validation handles valid readings, missing values, and boundary corrections."""
    loader = SWaTDataLoader()
    
    # Valid record
    valid_raw = {
        "Timestamp": "28/12/2015 10:29:14 AM",
        "FIT101": "2.49",
        "LIT101": "817.67",
        "AIT202": "8.46",
        "Normal/Attack": "Attack"
    }
    ok, clean, err = loader.validate_reading(valid_raw)
    assert ok is True
    assert clean["FIT101"] == 2.49
    assert clean["LIT101"] == 817.67
    assert clean["AIT202"] == 8.46
    assert clean["ground_truth_binary"] == 1
    assert clean["ground_truth_label"] == "Attack"

    # Out of range pH (corrected)
    invalid_ph = {"AIT202": "18.5"}
    ok, clean, err = loader.validate_reading(invalid_ph)
    assert ok is True
    assert clean["AIT202"] == 14.0  # Clamped to physical pH max


def test_stream_generator():
    """Verify stream_records yields exact count requested."""
    loader = SWaTDataLoader()
    records = list(loader.stream_records(interval_seconds=0.0, max_records=5, loop_infinitely=False))
    assert len(records) == 5
    for r in records:
        assert "LIT101" in r
        assert "ground_truth_label" in r


def test_replay_modes():
    """Verify configurable replay modes: normal-only, attack-only, and combined."""
    # 1. Normal-only mode
    loader_norm = SWaTDataLoader(replay_mode="normal")
    assert loader_norm.replay_mode == "normal"
    rec_norm = next(loader_norm.stream_records(interval_seconds=0.0, max_records=1, loop_infinitely=False))
    assert rec_norm["ground_truth_label"] == "Normal"
    assert rec_norm["ground_truth_binary"] == 0

    # 2. Attack-only mode
    loader_att = SWaTDataLoader(replay_mode="attack")
    assert loader_att.replay_mode == "attack"
    rec_att = next(loader_att.stream_records(interval_seconds=0.0, max_records=1, loop_infinitely=False))
    assert rec_att["ground_truth_label"] == "Attack"
    assert rec_att["ground_truth_binary"] == 1

    # 3. Combined chronological mode
    loader_comb = SWaTDataLoader(replay_mode="combined")
    assert loader_comb.replay_mode == "combined"
    rec_comb = next(loader_comb.stream_records(interval_seconds=0.0, max_records=1, loop_infinitely=False))
    assert rec_comb["ground_truth_label"] in ("Normal", "Attack")
