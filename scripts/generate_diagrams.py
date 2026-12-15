"""
Generate system architecture diagram and telemetry visual artifacts for PDF report and PowerPoint.
"""

from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import pandas as pd

import sys
sys.path.append(str(Path(__file__).resolve().parents[1]))
import config


def generate_architecture_diagram():
    """Generates a clean, crisp 6-layer system architecture diagram."""
    fig, ax = plt.subplots(figsize=(9, 6), dpi=150)
    ax.axis("off")

    layers = [
        {"num": "Layer 1", "title": "Data Source & Ingestion", "desc": "SWaT Dataset Loader (attack.csv / merged.csv)\nTelemetry Validation & Replay (0.05s - 5s)", "color": "#2c3e50"},
        {"num": "Layer 2", "title": "Data Streaming Platform", "desc": "Apache Kafka Broker (Port 9092)\nTopic: swat_water_telemetry | JSON Serialization", "color": "#16a085"},
        {"num": "Layer 3", "title": "Real-Time Stream Processor", "desc": "Python Stream Processor & Sliding Window Buffer\nRolling Averages, Min/Max, Water Treatment KPIs", "color": "#2980b9"},
        {"num": "Layer 4", "title": "Machine Learning Engine", "desc": "Random Forest Classifier (Joblib serialized)\nReal-time Inference (<2ms), Anomaly Probability", "color": "#8e44ad"},
        {"num": "Layer 5", "title": "Relational Storage Tier", "desc": "MySQL Server 8.0 (water_quality_analytics)\nTables: sensor_readings, ml_predictions, metrics, alerts", "color": "#d35400"},
        {"num": "Layer 6", "title": "Visualization & Monitoring", "desc": "Streamlit Interactive Industrial Dashboard\nPlotly Dynamic Charts, Auto-Refresh (2-5s), SCADA View", "color": "#c0392b"}
    ]

    y_pos = np.linspace(5.0, 0.8, len(layers))

    for idx, (layer, y) in enumerate(zip(layers, y_pos)):
        # Box
        rect = patches.FancyBboxPatch(
            (0.8, y - 0.32), 7.4, 0.64,
            boxstyle="round,pad=0.08,rounding_size=0.12",
            facecolor=layer["color"],
            edgecolor="#ffffff",
            linewidth=1.2,
            alpha=0.95
        )
        ax.add_patch(rect)

        # Layer number tag
        ax.text(1.5, y + 0.08, layer["num"], fontsize=10, fontweight="bold", color="#ecf0f1", ha="center")
        ax.text(1.5, y - 0.14, layer["title"], fontsize=8.5, fontweight="bold", color="#ffffff", ha="center")

        # Layer description
        ax.text(3.0, y, layer["desc"], fontsize=8.5, color="#ffffff", ha="left", va="center")

        # Flow Arrow
        if idx < len(layers) - 1:
            next_y = y_pos[idx + 1]
            ax.annotate(
                "",
                xy=(4.5, next_y + 0.33),
                xytext=(4.5, y - 0.33),
                arrowprops=dict(facecolor="#34495e", edgecolor="#2c3e50", width=1.5, headwidth=6, shrink=0.05)
            )

    ax.set_xlim(0, 9)
    ax.set_ylim(0, 6.2)
    plt.title("SWaT Real-Time Water Quality Monitoring & Anomaly Detection\nSix-Layer System Architecture", fontsize=12, fontweight="bold", pad=12)
    
    out_path = config.SCREENSHOTS_DIR / "architecture_diagram.png"
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.savefig(config.REPORTS_DIR / "architecture_diagram.png", dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Generated architecture diagram: {out_path}")


def generate_telemetry_sample_chart():
    """Generates a telemetry sample chart showing attack vs normal periods."""
    from src.data.data_loader import SWaTDataLoader
    loader = SWaTDataLoader()
    df = loader.load_dataset(nrows=300)

    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(9, 5.5), sharex=True, dpi=150)

    timesteps = np.arange(len(df))

    # 1. Level LIT101
    ax1.plot(timesteps, df["LIT101"], color="#2980b9", lw=1.5, label="LIT101 Tank Level (mm)")
    ax1.set_ylabel("Level (mm)", fontsize=8)
    ax1.grid(True, linestyle="--", alpha=0.5)
    ax1.legend(loc="upper right", fontsize=8)
    ax1.set_title("SWaT Multi-Stage Sensor Telemetry During Cyber-Physical Attack", fontsize=10, fontweight="bold")

    # 2. Inflow FIT101 & Chemical pH AIT202
    ax2.plot(timesteps, df["FIT101"], color="#27ae60", lw=1.5, label="FIT101 Inflow (m³/h)")
    ax2.plot(timesteps, df["AIT202"] / 3.0, color="#8e44ad", lw=1.2, linestyle="--", label="AIT202 pH (scaled)")
    ax2.set_ylabel("Flow / pH", fontsize=8)
    ax2.grid(True, linestyle="--", alpha=0.5)
    ax2.legend(loc="upper right", fontsize=8)

    # 3. Target Label (Attack vs Normal)
    labels = df["label_binary"]
    ax3.fill_between(timesteps, 0, labels, color="#e74c3c", alpha=0.4, label="Attack Period (Label=1)")
    ax3.step(timesteps, labels, color="#c0392b", lw=1.8)
    ax3.set_ylabel("Label", fontsize=8)
    ax3.set_xlabel("Sequential Telemetry Records (1 Hz)", fontsize=8)
    ax3.set_yticks([0, 1])
    ax3.set_yticklabels(["Normal", "Attack"])
    ax3.grid(True, linestyle="--", alpha=0.5)
    ax3.legend(loc="upper right", fontsize=8)

    plt.tight_layout()
    out_path = config.SCREENSHOTS_DIR / "telemetry_time_series.png"
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.savefig(config.REPORTS_DIR / "telemetry_time_series.png", dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Generated telemetry time series chart: {out_path}")


if __name__ == "__main__":
    generate_architecture_diagram()
    generate_telemetry_sample_chart()
