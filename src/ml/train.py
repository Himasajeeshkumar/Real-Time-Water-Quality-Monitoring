"""
Layer 4: Machine Learning Offline Training Script.
Trains and evaluates a Random Forest Classifier on SWaT dataset telemetry
using a strict chronological train/test split with temporal embargo buffer.
Prevents data leakage from temporally adjacent records and holds out future attack episodes.
Calculates Accuracy, Precision, Recall, F1-Score, ROC-AUC, Confusion Matrix,
and isolated single-sample inference latency.
"""

import json
import time
import logging
from pathlib import Path
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
    classification_report
)
import joblib

import sys
sys.path.append(str(Path(__file__).resolve().parents[2]))
import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("SWaT_ML_Trainer")


def load_chronological_data(train_ratio: float = 0.70, gap_records: int = 300):
    """
    Loads telemetry using a strict chronological holdout strategy:
    - First 70% of chronological timeline is assigned to training.
    - An embargo/buffer gap of 300 seconds (5 minutes) separates train and test sets
      to ensure temporally adjacent records do not leak between partitions.
    - The final ~30% of the timeline is assigned to testing (evaluating on future chronological records).
    - Preserves class balance across both partitions without random record shuffling across splits.
    """
    attack_file = config.DATASETS_DIR / "attack.csv"
    normal_file = config.DATASETS_DIR / "normal.csv"

    if not attack_file.exists() or not normal_file.exists():
        raise FileNotFoundError(f"Datasets must exist in {config.DATASETS_DIR}")

    logger.info("Loading SWaT attack telemetry chronologically...")
    df_attack = pd.read_csv(attack_file)
    df_attack.columns = [c.strip() for c in df_attack.columns]
    df_attack["label"] = 1

    total_attacks = len(df_attack)
    logger.info(f"Loaded {total_attacks} total attack records from {attack_file.name}")

    logger.info("Loading balanced SWaT normal telemetry chronologically...")
    # Load matching number of normal records to maintain a methodologically balanced evaluation
    df_normal = pd.read_csv(normal_file, nrows=total_attacks)
    df_normal.columns = [c.strip() for c in df_normal.columns]
    df_normal["label"] = 0
    logger.info(f"Loaded {len(df_normal)} normal operational records from {normal_file.name}")

    # Chronological partition points
    train_n = int(total_attacks * train_ratio)
    test_start = train_n + gap_records

    logger.info(
        f"Chronological Split Plan: Train [0 to {train_n}], "
        f"Embargo Gap [{train_n} to {test_start}] ({gap_records} records / ~5 mins), "
        f"Test [{test_start} to {total_attacks}]"
    )

    # Partition without temporal leakage
    att_train = df_attack.iloc[:train_n].copy()
    att_test = df_attack.iloc[test_start:].copy()

    norm_train = df_normal.iloc[:train_n].copy()
    norm_test = df_normal.iloc[test_start:].copy()

    # Combine partitions
    train_df = pd.concat([norm_train, att_train], ignore_index=True)
    test_df = pd.concat([norm_test, att_test], ignore_index=True)

    # Shuffle training set for stable tree bootstrap sampling (train set only!)
    train_df = train_df.sample(frac=1.0, random_state=42).reset_index(drop=True)
    # Test set remains strictly chronological forward in time

    # Extract clean feature matrix (strictly exclude metadata and label)
    exclude_cols = [config.TIMESTAMP_COLUMN, "Timestamp", config.TARGET_COLUMN, "Normal/Attack", "label"]
    feature_cols = [c for c in train_df.columns if c not in exclude_cols]

    for col in feature_cols:
        train_df[col] = pd.to_numeric(train_df[col], errors="coerce").fillna(0.0)
        test_df[col] = pd.to_numeric(test_df[col], errors="coerce").fillna(0.0)

    X_train = train_df[feature_cols]
    y_train = train_df["label"]
    X_test = test_df[feature_cols]
    y_test = test_df["label"]

    logger.info(
        f"Final Dataset Partitions: Train={X_train.shape[0]} samples "
        f"(Normal={sum(y_train==0)}, Attack={sum(y_train==1)}), "
        f"Test={X_test.shape[0]} samples (Normal={sum(y_test==0)}, Attack={sum(y_test==1)})"
    )
    return X_train, y_train, X_test, y_test, feature_cols


def benchmark_inference_latency(model, feature_cols, num_trials: int = 1000):
    """
    Rigorously benchmarks isolated single-sample ML inference latency.
    Excludes database, Kafka, and file I/O overhead.
    Evaluates both NumPy array and DataFrame inputs over 1,000 trials.
    """
    logger.info(f"Benchmarking isolated ML inference latency over {num_trials} trials...")
    sample_arr = np.zeros((1, len(feature_cols)), dtype=np.float64)
    sample_df = pd.DataFrame(sample_arr, columns=feature_cols)

    # Warm-up phase (50 iterations)
    for _ in range(50):
        _ = model.predict(sample_arr)
        _ = model.predict(sample_df)

    # Benchmark NumPy array with warning suppression
    arr_latencies = []
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for _ in range(num_trials):
            t0 = time.perf_counter()
            _ = model.predict(sample_arr)
            t1 = time.perf_counter()
            arr_latencies.append((t1 - t0) * 1000.0)

    # Benchmark pandas DataFrame
    df_latencies = []
    for _ in range(num_trials):
        t0 = time.perf_counter()
        _ = model.predict(sample_df)
        t1 = time.perf_counter()
        df_latencies.append((t1 - t0) * 1000.0)

    arr_latencies = np.array(arr_latencies)
    df_latencies = np.array(df_latencies)

    bench_results = {
        "num_trials": num_trials,
        "numpy_array_latency_ms": {
            "mean": float(np.mean(arr_latencies)),
            "median": float(np.median(arr_latencies)),
            "std": float(np.std(arr_latencies)),
            "p95": float(np.percentile(arr_latencies, 95)),
            "p99": float(np.percentile(arr_latencies, 99))
        },
        "dataframe_latency_ms": {
            "mean": float(np.mean(df_latencies)),
            "median": float(np.median(df_latencies)),
            "std": float(np.std(df_latencies)),
            "p95": float(np.percentile(df_latencies, 95)),
            "p99": float(np.percentile(df_latencies, 99))
        }
    }

    logger.info(
        f"Benchmark Complete: NumPy Mean={bench_results['numpy_array_latency_ms']['mean']:.2f} ms "
        f"(Median={bench_results['numpy_array_latency_ms']['median']:.2f} ms), "
        f"DataFrame Mean={bench_results['dataframe_latency_ms']['mean']:.2f} ms "
        f"(Median={bench_results['dataframe_latency_ms']['median']:.2f} ms)"
    )
    return bench_results


def train_and_evaluate():
    """Executes chronological model training, evaluation, latency benchmarking, and serialization."""
    logger.info("Starting Machine Learning Training Pipeline with Chronological Evaluation...")
    
    X_train, y_train, X_test, y_test, feature_cols = load_chronological_data()

    logger.info("Training Random Forest Classifier (n_estimators=100, max_depth=16)...")
    rf_model = RandomForestClassifier(
        n_estimators=100,
        max_depth=16,
        min_samples_split=5,
        min_samples_leaf=2,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1
    )

    t0_train = time.perf_counter()
    rf_model.fit(X_train, y_train)
    train_duration_sec = time.perf_counter() - t0_train
    logger.info(f"Model training completed in {train_duration_sec:.2f} seconds.")

    # Chronological Evaluation on future test holdout (300s embargo buffer)
    logger.info("Evaluating model on chronological test holdout...")
    y_pred = rf_model.predict(X_test)
    y_pred_proba = rf_model.predict_proba(X_test)[:, 1]

    # Metrics
    acc = accuracy_score(y_test, y_pred)
    prec = precision_score(y_test, y_pred)
    rec = recall_score(y_test, y_pred)
    f1 = f1_score(y_test, y_pred)
    roc_auc = roc_auc_score(y_test, y_pred_proba)
    cm = confusion_matrix(y_test, y_pred).tolist()
    cls_report = classification_report(y_test, y_pred, target_names=["Normal", "Attack"], output_dict=True)

    print("\n" + "=" * 55)
    print("      CHRONOLOGICAL MODEL EVALUATION RESULTS")
    print("=" * 55)
    print(f"Evaluation Strategy: Chronological Holdout (70% Train, 30% Test)")
    print(f"Temporal Embargo Gap: 300 seconds (No adjacent record leakage)")
    print(f"Test Set Size:       {len(X_test)} samples")
    print(f"Accuracy:            {acc * 100:.2f}%")
    print(f"Precision (Attack):  {prec * 100:.2f}%")
    print(f"Recall (Attack):     {rec * 100:.2f}%")
    print(f"F1-Score:            {f1 * 100:.2f}%")
    print(f"ROC-AUC:             {roc_auc:.4f}")
    print("=" * 55)
    print("Confusion Matrix:")
    print(np.array(cm))
    print("=" * 55 + "\n")

    # Benchmarking Latency Separately
    latency_benchmark = benchmark_inference_latency(rf_model, feature_cols, num_trials=1000)

    # Feature Importance (Gini Impurity)
    importances = rf_model.feature_importances_
    sorted_idx = np.argsort(importances)[::-1]
    top_features = [
        {"feature": feature_cols[idx], "importance": float(importances[idx])}
        for idx in sorted_idx[:20]
    ]

    print("Top 10 Most Critical Sensors/Actuators for Anomaly Detection:")
    for rank, item in enumerate(top_features[:10], 1):
        print(f"  {rank:2d}. {item['feature']:<10} (Importance: {item['importance']:.4f})")

    # Save Model Artifacts
    logger.info(f"Saving updated model to {config.MODEL_PATH}...")
    model_bundle = {
        "model": rf_model,
        "feature_names": feature_cols,
        "version": "2.0.0-chronological",
        "algorithm": "RandomForestClassifier",
        "evaluation_strategy": "Chronological Holdout with 300s Embargo Buffer",
        "trained_date": "2026-10-30"
    }
    joblib.dump(model_bundle, config.MODEL_PATH)

    # Save Metrics JSON for Dashboard and Reports
    metrics_data = {
        "accuracy": float(acc),
        "precision": float(prec),
        "recall": float(rec),
        "f1_score": float(f1),
        "roc_auc": float(roc_auc),
        "confusion_matrix": cm,
        "classification_report": cls_report,
        "top_features": top_features,
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "feature_count": int(len(feature_cols)),
        "evaluation_strategy": "Chronological Holdout (70% Train, 30% Test, 300s Gap)",
        "inference_latency_benchmark": latency_benchmark
    }
    with open(config.METRICS_PATH, "w") as f:
        json.dump(metrics_data, f, indent=4)
    logger.info(f"Saved verified metrics to {config.METRICS_PATH}")

    # Generate Evaluation Charts
    plot_evaluation_charts(cm, top_features)
    logger.info("Evaluation charts created.")

    return metrics_data


def plot_evaluation_charts(cm, top_features):
    """Generates charts for the project report and dashboard."""
    # 1. Confusion Matrix Plot
    plt.figure(figsize=(5.5, 4.5), dpi=150)
    sns.heatmap(
        cm,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=["Normal", "Attack"],
        yticklabels=["Normal", "Attack"],
        cbar=False
    )
    plt.title("Random Forest Confusion Matrix\n(Chronological Holdout Evaluation)", fontsize=11, pad=10)
    plt.xlabel("Predicted Label", fontsize=9)
    plt.ylabel("True Label", fontsize=9)
    plt.tight_layout()
    cm_path = config.SCREENSHOTS_DIR / "confusion_matrix.png"
    plt.savefig(cm_path, dpi=150, bbox_inches="tight")
    plt.savefig(config.REPORTS_DIR / "confusion_matrix.png", dpi=150, bbox_inches="tight")
    plt.close()

    # 2. Top Feature Importance Bar Chart
    feats = [item["feature"] for item in top_features[:15]][::-1]
    scores = [item["importance"] for item in top_features[:15]][::-1]

    plt.figure(figsize=(7.5, 5), dpi=150)
    plt.barh(feats, scores, color="#1f77b4", edgecolor="#0e4166")
    plt.title("Top 15 SWaT Telemetry Feature Importances (Gini)", fontsize=11, pad=10)
    plt.xlabel("Relative Gini Importance", fontsize=9)
    plt.ylabel("Sensor / Actuator ID", fontsize=9)
    plt.grid(axis="x", linestyle="--", alpha=0.6)
    plt.tight_layout()
    fi_path = config.SCREENSHOTS_DIR / "feature_importance.png"
    plt.savefig(fi_path, dpi=150, bbox_inches="tight")
    plt.savefig(config.REPORTS_DIR / "feature_importance.png", dpi=150, bbox_inches="tight")
    plt.close()


if __name__ == "__main__":
    train_and_evaluate()
