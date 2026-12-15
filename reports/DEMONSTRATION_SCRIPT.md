# College Demonstration and Presentation Script

## Real-Time Water Quality Monitoring & Anomaly Detection Using Machine Learning
**Project Defense & Evaluator Demonstration Walkthrough**

---

## 1. Pre-Demonstration Setup Checklist (5 Minutes Before Defense)

1. Open **Google Chrome** or **Microsoft Edge**.
2. Open **two or three PowerShell windows** side-by-side on your desktop.
3. Check database backend status (MySQL 8.0 service running or SQLite fallback available).
4. Verify the trained model artifact exists in `models/swat_random_forest.joblib` and metrics in `models/model_metrics.json`.
5. Pre-launch the Streamlit dashboard in Terminal 1:
   ```powershell
   cd c:\Users\himas\Real_Time_Water_Quality_Analytics
   streamlit run src/dashboard/app.py
   ```
   Navigate to `http://localhost:8501`.

---

## 2. Demonstration Flow: Step-by-Step Script

### Part 1: High-Level Introduction (1–2 Minutes)
**What to say to the Examiner:**
> *"Respected Examiners, our mini-project is titled 'Real-Time Water Quality Monitoring and Anomaly Detection Using Machine Learning'. We implemented an end-to-end data stream analytics solution on the Secure Water Treatment (SWaT) cyber-physical testbed dataset from SUTD. The system follows a rigorous six-layer architecture spanning data replay, Apache Kafka messaging, Python real-time stream processing, Random Forest anomaly detection, relational storage with MySQL 8.0, and an interactive Streamlit operations dashboard."*

---

### Part 2: Show Architecture and Test Verification (1 Minute)
**Actions:**
1. Open the **Architecture Guide** tab or display `reports/architecture_diagram.png`.
2. Run the automated test suite in PowerShell to prove system integrity:
   ```powershell
   python -m pytest tests/ -v
   ```
**What to say to the Examiner:**
> *"To ensure scientific rigor and data integrity across all layers, we developed a 14-test automated suite using Pytest. As shown in the terminal output, 13 core unit and integration tests pass cleanly, verifying schema normalization, isolated inference latency benchmarking, multi-table database operations, and end-to-end pipeline streaming. The live Kafka broker transport test is conditionally executed and reports diagnostic skip status if the broker daemon is offline, ensuring honest and transparent test reporting."*

---

### Part 3: Live Streaming Telemetry Demonstration (2–3 Minutes)
**Actions:**
1. Open a new PowerShell terminal and start the telemetry producer:
   ```powershell
   python src/producer/kafka_producer.py --interval 0.5
   ```
2. In another terminal, start the stream processor (if not already running):
   ```powershell
   python src/processor/stream_processor.py
   ```
3. Switch your screen to the **Streamlit Dashboard** (`http://localhost:8501`).
4. Point out the live updating metrics on the dashboard:
   - **Active Database Backend** badge in the header (`MySQL 8.0` or `SQLite Fallback`).
   - **Total Ingested Events** counter incrementing continuously.
   - **System Health Score** responding dynamically to anomaly probability.
   - **Live Prediction Feed** showing Ground Truth vs Predicted Label and inference latency in milliseconds (~32 ms).

**What to say to the Examiner:**
> *"Notice the terminal emitting telemetry records from the SWaT dataset. Our stream processor is consuming these records, updating its 20-period sliding window deque, evaluating the 51-sensor feature vector with our trained Random Forest model in ~32 milliseconds, and writing metrics directly to the database. The dashboard queries the database every 2 to 3 seconds to render live updates without full page reloads."*

---

### Part 4: Explain SCADA Stages & Multi-Sensor Trends (2 Minutes)
**Actions:**
1. Click on the **🏭 SCADA Operations** tab.
2. Explain the 6 physical treatment stages:
   - **Stage 1:** Raw Water Tank (Level `LIT101` and Inflow `FIT101`).
   - **Stage 2:** Chemical Dosing (`AIT202` pH and `AIT201` Conductivity).
   - **Stage 3:** Ultrafiltration Membrane Differential Pressure (`DPIT301`).
   - **Stage 5:** Reverse Osmosis Membrane Inlet Pressure (`PIT501`) and TDS Permeate Quality (`AIT501`).
3. Click on the **📈 Sensor Trends & Rolling Averages** tab:
   - Show how the instantaneous reading traces the rolling average line.
   - Highlight regulatory threshold boundaries (e.g., pH 6.5–8.5).

**What to say to the Examiner:**
> *"In a municipal water plant, operators need visibility into all physical processes. Our dashboard breaks down the telemetry into the 6 physical SWaT stages. In the Trend charts, we overlay instantaneous sensor telemetry against the 20-period rolling average. When an attack alters the flow or level, the deviation from the rolling baseline is immediately apparent."*

---

### Part 5: Machine Learning Anomaly Detection & Alerts (2 Minutes)
**Actions:**
1. Click on the **🤖 Machine Learning Diagnostics** tab.
2. Highlight:
   - **Live Anomaly Probability Chart:** Shows attack confidence spiking towards 1.0 during cyber-attack periods.
   - **Confusion Matrix:** Explain that under a strict chronological holdout evaluation with a 300-second embargo buffer, our model achieved **97.23% accuracy** and **100.00% recall** on 32,174 held-out future records, with zero false negatives on future chronological telemetry.
   - **Feature Importances:** Point out `AIT501`, `AIT201`, `AIT504`, `AIT202`, and `PIT503`.
3. Click on the **🚨 Anomaly Alert Center** tab:
   - Point out recent critical alerts showing the affected stage, anomalous sensor, and root cause.

**What to say to the Examiner:**
> *"Rather than relying on random train-test splitting which leaks temporally adjacent SCADA readings, we trained our model on the first 70% of the operational timeline and evaluated on the final 30% after a 5-minute embargo gap. The model achieved 97.23% accuracy, 94.75% precision, and 100% recall—meaning zero attacks were missed. Furthermore, feature importance shows that Stage 5 reverse osmosis conductivity (AIT501) and Stage 2 pH (AIT202) are the primary physical indicators of tampering."*

---

### Part 6: Concluding the Demonstration
**What to say to the Examiner:**
> *"In conclusion, this project provides a functional, end-to-end streaming architecture for protecting critical water infrastructure using distributed messaging, sliding-window stream analytics, and machine learning. All source code, comprehensive academic reports, slide decks, and automated test suites are organized in the project repository. Thank you, and we welcome any questions!"*
