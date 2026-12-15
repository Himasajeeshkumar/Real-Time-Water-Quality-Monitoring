"""
Tests for Layer 4: Machine Learning Model and Inference.
Validates model persistence, chronological evaluation metrics,
and isolated single-sample inference latency.
"""

from pathlib import Path
import json
import pytest
import numpy as np
import pandas as pd
import joblib
import sys
sys.path.append(str(Path(__file__).resolve().parents[1]))

import config


def test_model_artifact_exists():
    """Verify saved model and metrics files exist."""
    assert config.MODEL_PATH.exists(), "Trained model joblib file missing"
    assert config.METRICS_PATH.exists(), "Model metrics JSON file missing"


def test_model_metrics_content():
    """Verify metrics values meet chronological evaluation criteria."""
    with open(config.METRICS_PATH, "r") as f:
        metrics = json.load(f)
    
    assert metrics["accuracy"] >= 0.90
    assert metrics["precision"] >= 0.90
    assert metrics["recall"] >= 0.90
    assert metrics["f1_score"] >= 0.90
    assert metrics["roc_auc"] >= 0.90
    assert len(metrics["top_features"]) >= 10
    assert "inference_latency_benchmark" in metrics
    assert "numpy_array_latency_ms" in metrics["inference_latency_benchmark"]
    assert "dataframe_latency_ms" in metrics["inference_latency_benchmark"]


def test_model_inference():
    """Verify single-sample prediction output and probability bounds."""
    bundle = joblib.load(config.MODEL_PATH)
    model = bundle["model"]
    feature_names = bundle["feature_names"]
    
    assert len(feature_names) == 51

    sample_df = pd.DataFrame(np.zeros((1, 51)), columns=feature_names)
    
    pred = model.predict(sample_df)
    proba = model.predict_proba(sample_df)
    
    assert pred[0] in (0, 1)
    assert 0.0 <= proba[0, 1] <= 1.0
