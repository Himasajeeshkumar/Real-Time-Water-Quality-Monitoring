# Complete Application Execution Guide

## Real-Time Water Quality Monitoring and Anomaly Detection Using Machine Learning
**Step-by-Step Startup Sequence, Configuration, and Multi-Process Pipeline Orchestration**

---

## 1. Startup Sequence Overview

To run the complete end-to-end streaming application, launch components in the following chronological sequence:

```
[Step 1: Database]   Initialize Schema -> MySQL Server 8.0 / SQLite Fallback
        │
[Step 2: ML Model]   Train & Benchmark Chronological Random Forest (train.py)
        │
[Step 3: Messaging]  Launch Zookeeper -> Launch Apache Kafka Broker (port 9092)
        │
[Step 4: Processor]  Start Python Stream Processor (stream_processor.py)
        │
[Step 5: Dashboard]  Start Streamlit Monitoring UI (streamlit run app.py)
        │
[Step 6: Ingestion]  Start SWaT Telemetry Replay Producer (kafka_producer.py)
```

---

## 2. Configuration Options (`.env`)

The project environment is controlled via the `.env` file (see `.env.example`):

| Variable | Default Value | Description |
|---|---|---|
| `KAFKA_BOOTSTRAP_SERVERS` | `localhost:9092` | Address of Apache Kafka broker |
| `KAFKA_TOPIC` | `swat_water_telemetry` | Telemetry event topic name |
| `MYSQL_HOST` | `localhost` | MySQL 8.0 server host |
| `MYSQL_PORT` | `3306` | MySQL server port |
| `MYSQL_USER` | `root` | MySQL database user |
| `MYSQL_PASSWORD` | `<your_mysql_password>` | Set your local MySQL root password |
| `MYSQL_DATABASE` | `water_quality_analytics` | Database schema name |
| `STRICT_MYSQL_MODE` | `true` | When set to `true`, strictly mandates MySQL connectivity and raises an error on failure (for formal evaluation) |
| `USE_SQLITE_FALLBACK` | `false` | When set to `false`, disables SQLite fallback |
| `REPLAY_INTERVAL` | `1.0` | Pacing between simulated SCADA events |

### Dedicated MySQL Strict Mode Verification Tool
To verify the MySQL 8.0 connection, initialize the schema, verify all 4 tables, and execute live CRUD tests without SQLite:
```powershell
python scripts/verify_mysql_strict.py
```

---

## 3. Terminal-by-Terminal Execution Instructions

Open separate PowerShell / Terminal windows for each service:

### Terminal 1: Database Initialization & Chronological ML Training
*Run once before launching continuous streaming services.*

```powershell
cd c:\Users\himas\Real_Time_Water_Quality_Analytics

# 1. Initialize Database Schema (Creates all 4 tables)
python src/database/init_db.py

# 2. Train Random Forest Classifier with Chronological Split & 300s Embargo
python src/ml/train.py
```

**Expected Training Output:**
- Evaluation Strategy: Chronological holdout (first 70% timeline for training, 300-second embargo buffer, final 30% timeline for testing).
- Training Samples: 76,468 | Test Samples: 32,174 (future chronological records).
- Test Accuracy: `97.23%`
- Test Precision (Attack): `94.75%`
- Test Recall (Attack): `100.00%` (Zero false negatives)
- Test F1-Score: `97.31%`
- ROC-AUC: `1.0000`
- Inference Latency Benchmark (1,000 trials): NumPy Mean `~32 ms`, DataFrame Mean `~34 ms`.
- Persisted Artifacts: `models/swat_random_forest.joblib`, `models/model_metrics.json`, and evaluation plots in `screenshots/` and `reports/`.

---

### Terminal 2: Apache Zookeeper (Kafka Coordinator)
*Start Zookeeper first to coordinate Kafka partitions.*

```powershell
# Navigate to Kafka root directory
cd C:\kafka

# Start Zookeeper service
.\bin\windows\zookeeper-server-start.bat .\config\zookeeper.properties
```
*Keep this terminal open and running.*

---

### Terminal 3: Apache Kafka Broker
*Start the Kafka broker on port 9092.*

```powershell
# Navigate to Kafka root directory
cd C:\kafka

# Start Kafka broker
.\bin\windows\kafka-server-start.bat .\config\server.properties
```
*Keep this terminal open and running.*

> **Single-Transport Fallback Architecture:** If running in an offline demonstration environment where Apache Kafka is not started, the pipeline automatically detects broker unavailability and directs events to a bounded inter-process file buffer (`.stream_buffer.jsonl`). When Kafka is running, all events strictly flow over the Kafka broker, eliminating duplicate processing. The fallback buffer automatically rotates when exceeding 10 MB to prevent unbounded disk growth.

---

### Terminal 4: Real-Time Stream Processor (Layers 3, 4, 5)
*Consumes events, computes sliding-window statistics, performs ML inference, and writes to MySQL / SQLite.*

```powershell
cd c:\Users\himas\Real_Time_Water_Quality_Analytics

python src/processor/stream_processor.py
```

**Expected Processor Output:**
- Displays active database backend: `[DATABASE] Active Backend: MySQL 8.0 Server (localhost:3306)` (or `SQLite Fallback`).
- Displays active transport: `[STREAM_PROCESSOR] Transport: KAFKA_BROKER (swat_water_telemetry)` (or `FALLBACK_STREAM_BUFFER`).
- Loads pre-trained Random Forest model (`swat_random_forest.joblib`).
- Continuously logs processed readings, ML prediction probabilities, inference latencies (~32 ms), and anomaly alerts.

---

### Terminal 5: Streamlit Web Dashboard (Layer 6)
*Launches the industrial SCADA monitoring operations dashboard.*

```powershell
cd c:\Users\himas\Real_Time_Water_Quality_Analytics

streamlit run src/dashboard/app.py
```

**Expected Dashboard Output:**
- Opens automatically in your browser at `http://localhost:8501`.
- Displays active database engine badge in top header and sidebar.
- Auto-refreshes every 2–5 seconds with fresh metrics from the database.
- Shows KPI summary cards, SCADA stage statuses (P1–P6), multi-sensor trend charts, ML anomaly probability timeline, and anomaly alert center.

---

### Terminal 6: SWaT Telemetry Kafka Producer (Layers 1 & 2)
*Continuously replays sensor events from dataset into Kafka.*

```powershell
cd c:\Users\himas\Real_Time_Water_Quality_Analytics

# Standard replay (1.0 second per record)
python src/producer/kafka_producer.py --interval 1.0

# Fast evaluation replay (0.2 seconds per record)
python src/producer/kafka_producer.py --interval 0.2

# Replay specific number of records
python src/producer/kafka_producer.py --interval 0.5 --max 500
```

**Expected Producer Output:**
- Logs transport mode: `[KAFKA_BROKER] Sent event #...` or `[FALLBACK_STREAM_BUFFER] Buffered event #...`.
- Replays sanitized records with normalized physical bounds and ISO timestamps.

---

## 4. Diagnostics & Regression Testing

### Standalone Kafka Consumer Diagnostic
To inspect raw serialized JSON messages arriving on the Kafka topic:
```powershell
python src/processor/kafka_consumer.py
```

### Full Automated Pytest Suite
To verify the entire six-layer pipeline autonomously:
```powershell
python -m pytest tests/ -v
```
**Expected Result:** `13 passed, 1 skipped` (13 unit/integration tests pass; Kafka broker test skips honestly if Kafka broker is not actively listening on port 9092).

---

## 5. How to Gracefully Stop the System

To shut down the running pipeline safely:
1. In Terminal 6 (Producer): Press `Ctrl + C`.
2. In Terminal 4 (Stream Processor): Press `Ctrl + C`.
3. In Terminal 5 (Streamlit Dashboard): Press `Ctrl + C`.
4. In Terminal 3 (Kafka Broker): Press `Ctrl + C` (type `Y` to confirm).
5. In Terminal 2 (Zookeeper): Press `Ctrl + C` (type `Y` to confirm).
