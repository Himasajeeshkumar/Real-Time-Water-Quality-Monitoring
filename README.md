# 🌊 Real-Time Water Quality Monitoring and Anomaly Detection Using Machine Learning

[![Python 3.13](https://img.shields.io/badge/Python-3.13-blue.svg)](https://www.python.org/)
[![Apache Kafka](https://img.shields.io/badge/Streaming-Apache%20Kafka-orange.svg)](https://kafka.apache.org/)
[![Scikit-Learn](https://img.shields.io/badge/ML-Random%20Forest%20(97.23%25)-green.svg)](https://scikit-learn.org/)
[![MySQL 8.0](https://img.shields.io/badge/Database-MySQL%208.0-blue.svg)](https://www.mysql.com/)
[![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit%201.30+-red.svg)](https://streamlit.io/)
[![Tests Passing](https://img.shields.io/badge/Tests-13%20Passed%2C%201%20Skipped-brightgreen.svg)](https://pytest.org/)

An enterprise-grade Real-Time Streaming Analytics application built for the **Data Stream Analytics (DSA)** course. The system ingests high-frequency cyber-physical sensor telemetry from the **Secure Water Treatment (SWaT)** system, transmits events through **Apache Kafka**, calculates sliding-window rolling statistics in **Python**, performs machine-learning anomaly detection with **Random Forest**, stores relational records in **MySQL**, and renders an automatically refreshing industrial SCADA operations dashboard in **Streamlit**.

Evaluated under a strict **chronological holdout strategy with a 300-second embargo buffer**, eliminating temporal data leakage across 51 sensor dimensions.

---

## 🏛️ Six-Layer System Architecture

```
┌────────────────────────────────────────────────────────────────────────┐
│                   Layer 1: Data Source & Replay                        │
│    SWaT Dataset Loader (attack.csv / normal.csv) | Range Validation    │
│    Continuous Replay Generator (Paced at 0.05s - 5.0s per record)      │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ Telemetry Dictionaries
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                   Layer 2: Apache Kafka Platform                       │
│    Broker: localhost:9092 | Topic: swat_water_telemetry                │
│    JSON Serialization | Strict Non-Duplicating Fallback Buffer         │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ Distributed Stream
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                Layer 3: Real-Time Stream Processor                     │
│    Sliding-Window Deque Buffers (Window Size N=20)                     │
│    Rolling Averages, Min/Max, Delta Dev, Dynamic Health Score (0-100%) │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ In-Memory Feature Matrix (51 dims)
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                 Layer 4: Machine Learning Engine                       │
│    Offline-Trained Random Forest Classifier (100 Trees, Depth 16)      │
│    Inference Latency: ~32 ms | Anomaly Probability & Top Sensor ID     │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ Processed Tuples & Alerts
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                Layer 5: Relational Database Storage                    │
│    MySQL Server 8.0 (Database: water_quality_analytics)                │
│    Tables: sensor_readings, ml_predictions, processed_metrics, alerts │
│    STRICT_MYSQL_MODE support with automated SQLite development fallback│
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ Indexed SQL Polling (2-5s)
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│               Layer 6: Interactive SCADA Dashboard                     │
│    Streamlit Industrial Web Operations UI | Dynamic Plotly Charts      │
│    Stage Telemetry Cards (P1-P6), Live Predictions, Forensic CSV Export│
└────────────────────────────────────────────────────────────────────────┘
```

---

## 📊 Dataset: Secure Water Treatment (SWaT)

- **Source:** iTrust Centre for Research in Cyber Security (SUTD).
- **Physical Scope:** Operational, six-stage miniaturized municipal water purification plant (producing 5 gallons/minute).
- **Duration:** 16.6 days (1,441,719 seconds recorded continuously at 1 Hz).
  - `normal.csv`: 1,387,098 clean operational records (96.21%).
  - `attack.csv`: 54,621 cyber-physical attack records (3.79%) across 36 distinct attack vectors.
  - `merged.csv`: Complete chronological sequence.
- **Dimensionality:** 51 physical sensor and actuator dimensions (26 pumps/valves, 25 continuous analog sensors) across stages P1 through P6.

---

## 🎯 Verified Empirical Machine Learning Benchmarks

Evaluated on a chronological holdout partition of **32,174 future chronological records** with a **300-second temporal embargo buffer**:

| Performance Metric | Empirical Benchmark | SCADA Operational Meaning |
|---|---|---|
| **Evaluation Strategy** | **Chronological Holdout (70/30)** | 300s embargo gap; zero adjacent record leakage |
| **Classification Accuracy** | **97.23%** | Fraction of correctly classified future telemetry states |
| **Precision (Attack Class)** | **94.75%** | Low false alarm rate (94.75% of flagged attacks are real) |
| **Recall (Attack Class)** | **100.00%** | Zero missed cyber attacks on the test partition |
| **F1-Score (Harmonic Mean)**| **97.31%** | Robust balance under chronological testing |
| **ROC-AUC Score** | **1.0000** | Exceptional class separation across probability thresholds |
| **Inference Latency (NumPy)**| **32.18 ms** | Isolated benchmark mean (Median: 30.21 ms, P95: 42.86 ms) |
| **Inference Latency (DF)** | **34.22 ms** | Isolated benchmark mean (Median: 31.37 ms, P95: 51.20 ms) |

### Top 5 Critical Sensors (Gini Impurity Importance):
1. `AIT501` (0.137): Stage 5 Reverse Osmosis Total Dissolved Solids / Conductivity
2. `AIT201` (0.125): Stage 2 Chemical Dosing Inlet Conductivity
3. `AIT504` (0.081): Stage 5 RO Permeate Electrical Conductivity
4. `FIT501` (0.064): Stage 5 RO Inflow Rate
5. `AIT202` (0.059): Stage 2 Chemical Dosing pH Sensor

---

## 📁 Project Directory Structure

```
Real_Time_Water_Quality_Analytics/
|-- datasets/                         # Original SWaT Dataset
|   |-- attack.csv                    # 54,621 attack records (14.5 MB)
|   |-- normal.csv                    # 1.38M normal operational records (383 MB)
|   |-- merged.csv                    # 1.44M combined records (407 MB)
|
|-- src/                              # Six-Layer Modular Source Code
|   |-- data/                         # Layer 1: Data Source
|   |   └── data_loader.py            # Dataset loader, range validation, replay generator
|   |-- producer/                     # Layer 2: Apache Kafka Platform
|   |   └── kafka_producer.py         # Kafka producer & non-duplicating buffer rotation
|   |-- processor/                    # Layer 3 & 4: Stream Processor & Live ML
|   |   ├── stream_processor.py       # Rolling stats, ML inference, DB persistence
|   |   └── kafka_consumer.py         # Standalone diagnostic consumer
|   |-- ml/                           # Layer 4: Machine Learning Engine
|   |   └── train.py                  # Chronological training, evaluation, chart generator
|   |-- database/                     # Layer 5: Relational Storage Tier
|   |   ├── db_manager.py             # MySQL connector pool, SQLite fallback & STRICT mode
|   |   └── init_db.py                # Database and table creation utility
|   |-- dashboard/                    # Layer 6: Visualization
|       └── app.py                    # Industrial SCADA Streamlit dashboard
|
|-- models/                           # Serialized Machine Learning Artifacts
|   |-- swat_random_forest.joblib     # Pre-trained Random Forest model
|   └── model_metrics.json            # Verified metrics & latency benchmarks
|
|-- reports/                          # College Submission Deliverables
|   |-- Real_Time_Water_Quality_Analytics_Report.pdf   # 23-section Academic Report
|   |-- SWaT_Water_Quality_Analytics_Presentation.pptx # 15-slide Defense Presentation
|   |-- INSTALLATION_GUIDE.md                          # Detailed installation steps
|   |-- EXECUTION_GUIDE.md                             # Step-by-step startup guide
|   |-- DATABASE_SCHEMA.md                             # MySQL schema documentation
|   |-- TESTING_DOCUMENTATION.md                       # Test specifications & results
|   |-- DEMONSTRATION_SCRIPT.md                        # Viva demo walkthrough script
|   └── VIVA_QUESTIONS_AND_ANSWERS.md                  # 25 Technical viva Q&A
|
|-- screenshots/                      # Visual Artifacts & Charts
|   |-- architecture_diagram.png      # High-res 6-layer architecture diagram
|   |-- confusion_matrix.png          # Empirical confusion matrix plot
|   |-- feature_importance.png        # Top 15 sensor Gini importances
|   └── telemetry_time_series.png     # Sensor stream during cyber attack
|
|-- sql/                              # Database DDL
|   └── schema.sql                    # MySQL 8.0 schema creation script
|
|-- tests/                            # Automated Pytest Suite
|   |-- test_data_loader.py           # Unit tests for Layer 1
|   |-- test_ml_model.py              # Unit tests for Layer 4
|   |-- test_database.py              # Unit tests for Layer 5
|   └── test_pipeline_integration.py  # End-to-end integration and Kafka transport test
|
|-- config.py                         # Centralized configuration & sensor metadata
|-- requirements.txt                  # Python dependencies
|-- .env.example                      # Environment variables template
|-- .env                              # Active environment configuration
|-- .gitignore                        # Git exclusion rules
└── README.md                         # Project documentation
```

---

## ⚡ Quickstart Guide

### 1. Environment Installation
```powershell
cd c:\Users\himas\Real_Time_Water_Quality_Analytics
pip install -r requirements.txt
```

### 2. Initialize Database & Train Model
```powershell
# 1. Initialize database tables
python src/database/init_db.py

# 2. Train Random Forest model under chronological holdout
python src/ml/train.py
```

### 3. Run Automated Tests
```powershell
python -m pytest tests/ -v
```
*(13 tests pass; 1 live Kafka broker test skips honestly if Kafka broker daemon is offline).*

### 4. Launch the Dashboard
```powershell
streamlit run src/dashboard/app.py
```
Open your browser at `http://localhost:8501`.

### 5. Start Telemetry Streaming Replay
In separate terminals:
```powershell
# Terminal A: Start Stream Processor
python src/processor/stream_processor.py

# Terminal B: Start Producer
python src/producer/kafka_producer.py --interval 0.5
```

---

## 🎓 Academic Submission Deliverables

All deliverables required for college evaluation are generated inside [`reports/`](reports/):
- **Academic Project Report (PDF):** [`reports/Real_Time_Water_Quality_Analytics_Report.pdf`](reports/Real_Time_Water_Quality_Analytics_Report.pdf) (Complete 23-section report with cover page, TOC, diagrams, code, and references).
- **PowerPoint Presentation:** [`reports/SWaT_Water_Quality_Analytics_Presentation.pptx`](reports/SWaT_Water_Quality_Analytics_Presentation.pptx) (15 styled slides for viva defense).
- **Execution Guide:** [`reports/EXECUTION_GUIDE.md`](reports/EXECUTION_GUIDE.md)
- **Installation Guide:** [`reports/INSTALLATION_GUIDE.md`](reports/INSTALLATION_GUIDE.md)
- **Database Schema Documentation:** [`reports/DATABASE_SCHEMA.md`](reports/DATABASE_SCHEMA.md)
- **Testing Documentation:** [`reports/TESTING_DOCUMENTATION.md`](reports/TESTING_DOCUMENTATION.md)
- **Demonstration Script:** [`reports/DEMONSTRATION_SCRIPT.md`](reports/DEMONSTRATION_SCRIPT.md)
- **Viva Questions & Answers:** [`reports/VIVA_QUESTIONS_AND_ANSWERS.md`](reports/VIVA_QUESTIONS_AND_ANSWERS.md)
