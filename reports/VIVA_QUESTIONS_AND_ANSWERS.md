# Comprehensive Viva Questions and Answers

## Real-Time Water Quality Monitoring & Anomaly Detection Using Machine Learning
**B.Tech Mini-Project Viva-Voce Examination Preparation**

---

### Q1. What is the Secure Water Treatment (SWaT) system, and why is it used in this project?
**Answer:**  
The Secure Water Treatment (SWaT) system is a miniaturized industrial testbed designed by iTrust at the Singapore University of Technology and Design (SUTD). It mimics a fully functional municipal water purification plant producing 5 gallons/minute of clean water across 6 physical stages (P1 to P6). It is the premier academic benchmark for cyber-physical security research because it contains genuine physical telemetry recorded during 36 systematic cyber attacks alongside clean baseline operations, capturing realistic non-linear sensor-actuator interactions.

---

### Q2. Explain the six layers of your application architecture.
**Answer:**  
1. **Layer 1 (Data Source):** `SWaTDataLoader` ingests the dataset, cleans column whitespace, parses timestamps, enforces physical boundaries (e.g., pH 0–14, non-negative flow), and replays records at configurable intervals.
2. **Layer 2 (Apache Kafka):** Distributed messaging broker on port 9092. The topic `swat_water_telemetry` receives JSON-serialized sensor events with fault-tolerant queuing and buffer rotation.
3. **Layer 3 (Stream Processor):** Python service maintaining sliding deque state (window size = 20) to compute rolling means, min/max values, anomaly density, and dynamic system health scores.
4. **Layer 4 (Machine Learning):** Pre-trained Random Forest Classifier executing isolated inference (~32 ms per single event) to output anomaly probability and classify Normal vs. Attack.
5. **Layer 5 (Relational Database):** MySQL Server 8.0 (`water_quality_analytics`) with SQLite fallback storing raw telemetry in `sensor_readings`, predictions in `ml_predictions`, rolling aggregates in `processed_metrics`, and incidents in `anomaly_alerts`.
6. **Layer 6 (Dashboard):** Streamlit web interface with Plotly interactive charts, stage-by-stage status cards, and auto-refresh (every 2–5 seconds).

---

### Q3. Why did you choose Random Forest over other algorithms like Logistic Regression, SVM, or Neural Networks?
**Answer:**  
Random Forest was chosen based on specific properties discovered during dataset inspection:
1. **Heterogeneous Feature Scales:** SWaT has 25 continuous analog sensors (e.g., LIT101 level [0–1000 mm], AIT202 pH [6–9]) and 26 discrete integer actuator states (pumps P101 [1/2], valves MV101 [0/1/2]). Tree ensembles handle mixed scales natively without requiring artificial scaling or one-hot encoding.
2. **Nonlinear Physical Thresholds:** Physical hydraulic processes (e.g., reverse osmosis differential pressure spikes when valves shut) exhibit sharp nonlinearities that linear models (like Logistic Regression) fail to separate.
3. **Fast Single-Event Inference (~32 ms):** Traversal of 100 decision trees in memory easily outpaces the 1.0-second SCADA sampling rate.
4. **Root-Cause Explainability:** Gini feature importance directly reveals which physical sensor deviated most, allowing immediate operator diagnosis.

---

### Q4. How do you prevent data leakage during machine learning training?
**Answer:**  
Data leakage is rigorously prevented through three safeguards:
1. **Feature Separation:** The target label (`Normal/Attack`) and metadata (`Timestamp`) are explicitly stripped before feature matrix `X` is constructed.
2. **Chronological Holdout Split:** Instead of random shuffling (which leaks temporally adjacent, auto-correlated SCADA readings between train and test sets), data is split chronologically: the first 70% of the timeline is reserved for training, and the final 30% is held out for testing.
3. **Temporal Embargo Gap:** A 300-second (5-minute) embargo gap separates the training set from the test set, ensuring that transitional physical states do not bleed into the evaluation partition and verifying detection on future chronological operational telemetry.

---

### Q5. What is the role of Apache Kafka in this system? Why not write directly from the data loader to the database?
**Answer:**  
Writing directly to the database creates tight coupling, blocking I/O, and vulnerability to backpressure:
1. **Decoupling:** Kafka separates high-frequency data ingestion from analytical consumers and storage engines.
2. **Buffering & Backpressure Management:** If the stream processor or MySQL experiences temporary load or restart, Kafka buffers messages safely on disk without dropping telemetry.
3. **Fan-Out Scalability:** Multiple downstream consumers (e.g., stream processors, long-term archival storage, real-time alert dispatchers) can subscribe to the same topic independently without burdening the producer.

---

### Q6. What happens if the Apache Kafka broker is not running during demonstration?
**Answer:**  
Our system includes a bounded **Hybrid Stream Buffer Fallback** mechanism:
- When Kafka is active, all events strictly route across the broker and no fallback records are written, eliminating duplicate processing.
- If the broker is unreachable, the producer catches the connection exception and logs `[FALLBACK_STREAM_BUFFER]`, appending serialized JSON events to `.stream_buffer.jsonl`.
- The fallback buffer enforces an automatic 10 MB rotation limit to prevent unbounded disk growth.
- The stream processor monitors transport status and periodically checks for broker recovery (every 20s).

---

### Q7. How does the stream processor maintain state across incoming stream events?
**Answer:**  
The stream processor maintains fixed-size double-ended queues (`collections.deque(maxlen=20)`) in memory for primary physical sensors (`LIT101`, `FIT101`, `AIT202`, `DPIT301`, `PIT501`, `AIT501`) and recent anomaly predictions. When a new event arrives, it is appended to the deque, automatically dropping the oldest record. The processor then computes rolling averages, minimums, maximums, and standard deviations in $O(1)$ amortized time.

---

### Q8. How do you distinguish between ground truth labels and model predictions?
**Answer:**  
In our architecture:
- `ground_truth_label` / `ground_truth_binary`: The historical label provided in the SWaT benchmark dataset.
- `predicted_label` / `predicted_binary`: The real-time classification generated by our Random Forest model based solely on the 51 sensor values.
- In both the database (`ml_predictions`) and the dashboard, both fields are stored and displayed side-by-side to continuously compute **Live Prediction Accuracy** (`is_correct = (predicted_binary == ground_truth_binary)`).

---

### Q9. What are the six physical stages of the SWaT water treatment system?
**Answer:**  
- **Stage 1 (P1 - Raw Water Intake):** Inflow pump P101, motorized valve MV101, tank level LIT101, inflow meter FIT101.
- **Stage 2 (P2 - Chemical Dosing):** Water pre-treatment: electrical conductivity AIT201, pH sensor AIT202, oxidation-reduction potential AIT203, chemical dosing pumps.
- **Stage 3 (P3 - Ultrafiltration):** Membrane filtration: differential pressure DPIT301, feed flow FIT301, UF feed pumps P301/P302.
- **Stage 4 (P4 - Dechlorination / UV):** Chlorine removal: UV unit UV401, chlorine sensors AIT401/AIT402, RO feed water level LIT401.
- **Stage 5 (P5 - Reverse Osmosis):** High pressure membrane purification: inlet pressure PIT501, permeate TDS conductivity AIT501, permeate flow FIT501.
- **Stage 6 (P6 - Backwash):** Membrane cleaning: backwash pump P602 and cleaning flow FIT601.

---

### Q10. What were the most critical sensors identified by your model's feature importance?
**Answer:**  
Our Random Forest model identified the top 5 sensors by Gini importance:
1. `AIT501` (Importance: 0.182): Stage 5 Reverse Osmosis total dissolved solids and conductivity.
2. `AIT201` (Importance: 0.120): Stage 2 Raw water conductivity.
3. `AIT504` (Importance: 0.098): Stage 5 RO permeate conductivity.
4. `AIT202` (Importance: 0.096): Stage 2 Chemical pH sensor.
5. `PIT503` (Importance: 0.086): Stage 5 Reverse Osmosis membrane backpressure.
This physically aligns with water treatment engineering: cyber attacks deliberately tamper with chemical dosing and high-pressure reverse osmosis membranes to cause chemical imbalance or physical rupture.

---

### Q11. What evaluation metrics did your model achieve under the corrected chronological evaluation?
**Answer:**  
Evaluating on a strict chronological holdout set of 32,174 balanced test samples (16,087 Normal and 16,087 Attack) across future operational records:
- **Accuracy:** 97.23%
- **Precision (Attack):** 94.75%
- **Recall (Attack):** 100.00% (Zero false negatives)
- **F1-Score:** 97.31%
- **ROC-AUC:** 1.0000
- **Confusion Matrix:** 15,196 True Negatives, 891 False Positives, 0 False Negatives, 16,087 True Positives.
- **Inference Latency Benchmark (1,000 trials):** NumPy single-sample Mean: 32.18 ms (Median: 30.21 ms, P95: 42.86 ms); DataFrame single-sample Mean: 34.22 ms (Median: 31.37 ms, P95: 51.20 ms).

---

### Q12. How is the System Health Score calculated in your stream processor?
**Answer:**  
The System Health Score is a dynamic index starting at 100.0% (optimal baseline). For each event, penalties are applied:
$$\text{Health Penalty} = \left(\frac{\text{Active Anomalies in Window}}{N}\right) \times 50.0 + (\text{Current Anomaly Probability}) \times 50.0$$
$$\text{System Health Score} = \max(0.0, \min(100.0, 100.0 - \text{Health Penalty}))$$
This penalizes both persistent attack density across the sliding window and instant high-confidence attack spikes.

---

### Q13. How does the dashboard achieve automatic refreshing without flickering?
**Answer:**  
The Streamlit dashboard uses a configurable auto-refresh loop (`time.sleep(refresh_rate); st.rerun()`) set between 2 and 5 seconds. On every rerun, it invokes lightweight, indexed SQL queries against MySQL / SQLite to fetch the latest 50 records and summary KPIs, and Plotly updates the charts with GPU-accelerated WebGL/Canvas rendering.

---

### Q14. What tables exist in your database, and how are they indexed?
**Answer:**  
The database `water_quality_analytics` contains 4 tables:
1. `sensor_readings`: Raw multi-stage telemetry (indexed on `recorded_at`).
2. `ml_predictions`: ML predictions, confidence, and latency (indexed on `created_at` and `predicted_label`).
3. `processed_metrics`: Rolling statistics and health index (indexed on `created_at`).
4. `anomaly_alerts`: Critical alerts and stage mapping (indexed on `alert_level` and `created_at`).

---

### Q15. How does the system handle an attack that spoofed a water level sensor (LIT101)?
**Answer:**  
When an attacker spoofs `LIT101` (e.g., reporting 500 mm when the physical tank is overflowing at 900 mm), the physical relationship between the inflow rate (`FIT101`), pump state (`P101`), and downstream Stage 2 intake diverges. The Random Forest model recognizes this multivariate contradiction across the 51-sensor feature vector, triggers an Attack prediction with >95% probability, identifies `LIT101` as having the highest standard deviation from rolling average, and dispatches a `CRITICAL` alert mapped to `Stage P1`.

---

### Q16. Can your stream processor retrain the machine learning model on every incoming Kafka message? Why or why not?
**Answer:**  
No! Re-training on every incoming event is technically unacceptable in a real-time streaming architecture:
1. Re-training an ensemble of 100 trees on tens of thousands of samples takes several seconds, which would instantly choke a 1 Hz real-time stream.
2. Ingesting unverified stream data directly into training induces model poisoning if an attacker injects malicious data.
The correct paradigm (which we implemented) is **offline training with online low-latency inference**: the model is trained once, serialized via Joblib, loaded into memory at startup, and performs rapid forward-pass predictions (~32 ms) on incoming messages.

---

### Q17. What are the advantages of using JSON serialization over binary serialization like Avro or Protobuf for this project?
**Answer:**  
While Avro and Protobuf offer slightly smaller byte payloads, JSON was selected because:
1. **Human Readability & SCADA Debugging:** Operators and examiners can inspect raw Kafka messages directly using standard terminal tools.
2. **Schema Flexibility:** Telemetry dictionaries convert natively to Python dictionaries and pandas DataFrames without compiling schema code.
3. **Bandwidth Overhead:** At 1 event per second, JSON bandwidth overhead is negligible (~1.5 KB/sec).

---

### Q18. How does the pipeline ensure high availability if MySQL is down?
**Answer:**  
The `DatabaseManager` class tests MySQL connectivity at initialization. If MySQL is unreachable, it logs a warning and activates an identical SQLite database (`water_quality_analytics.db`). All queries, transactional inserts, and table creations execute without interruption. Additionally, `STRICT_MYSQL_MODE=true` can be set in `.env` to enforce strict MySQL usage during formal evaluations.

---

### Q19. What is the difference between Precision and Recall in cyber-physical anomaly detection?
**Answer:**  
- **Precision:** $\frac{TP}{TP + FP}$ — Out of all predicted attacks, what fraction were genuine cyber attacks? High precision (94.75%) ensures plant operators are not desensitized by false alarms.
- **Recall:** $\frac{TP}{TP + FN}$ — Out of all genuine attacks launched on the plant, what fraction did the model successfully detect? High recall (100.00%) is paramount in water infrastructure to ensure zero missed contamination or physical tampering incidents.

---

### Q20. What is the difference between batch processing and stream processing?
**Answer:**  
- **Batch Processing:** Processes bounded, static blocks of data collected over hours or days (e.g., nightly report jobs). High latency, high throughput.
- **Stream Processing:** Ingests and processes unbounded, continuous sequences of events item-by-item as they arrive with low latency (e.g., our Kafka and Python sliding-window pipeline).

---

### Q21. How do you deploy this system in an actual industrial municipal plant?
**Answer:**  
In a real industrial plant:
1. PLCs and RTUs transmit Modbus TCP/IP or OPC-UA signals to an industrial edge gateway running our Kafka Producer.
2. The Kafka cluster and Stream Processor run on high-availability edge nodes or industrial on-prem servers.
3. Upon detection of a `CRITICAL` alert, the stream processor dispatches an interlock command back to the PLC to shut down inlet pump `P101` and alert operators via SMS/PagerDuty.

---

### Q22. What unit and integration tests were conducted?
**Answer:**  
We created a 14-test automated suite using Pytest covering:
1. `test_data_loader.py` (4 tests): 51-sensor discovery, schema normalization, physical range clamping, replay generation.
2. `test_ml_model.py` (3 tests): Model persistence, chronological metrics verification (>=90%), single-event inference latency benchmarking.
3. `test_database.py` (5 tests): Inserts into `sensor_readings`, `ml_predictions`, `processed_metrics`, `anomaly_alerts`, KPI aggregation, and active backend detection.
4. `test_pipeline_integration.py` (2 tests): Local end-to-end multi-layer pipeline (PASSED), and live Kafka broker transport integration test (SKIPPED with clear diagnostic when local broker is offline).

---

### Q23. What are the key limitations of your current implementation?
**Answer:**  
1. **Supervised Learning Constraint:** The Random Forest relies on labeled historical attack patterns; novel zero-day attacks with completely unprecedented sensor profiles may exhibit lower confidence.
2. **Single-Node Kafka Deployment:** In production, Kafka requires a multi-broker cluster with distributed Zookeeper / KRaft consensus for fault tolerance.
3. **Testbed vs Industrial Scale:** SWaT is a 5 gal/min municipal testbed; a full-scale municipal plant with hundreds of sub-treatment stages would require partitioned Kafka topics and distributed stream processing (e.g., Apache Flink).

---

### Q24. How could you extend this project with Deep Learning?
**Answer:**  
We can deploy an **LSTM-Autoencoder** or **Temporal Convolutional Network (TCN)**:
1. Train the autoencoder solely on the 1.38 million normal records (`normal.csv`) to learn the reconstruction manifold of clean operations.
2. At runtime, compute the reconstruction error: if an anomaly occurs, the reconstruction error spikes, enabling unsupervised zero-day anomaly detection without requiring labeled attack data.

---

### Q25. What is the final takeaway of your mini-project?
**Answer:**  
Our mini-project proves that high-frequency SCADA telemetry from municipal water systems can be processed in real time using open-source, scalable technologies. By combining Apache Kafka, sliding-window stream analytics, Random Forest classification, and an interactive Streamlit dashboard, the system detects physical and cyber attacks with 97.23% accuracy and 100.00% recall (zero false negatives) at ~32 ms single-event inference latency, providing actionable explainability to safeguard public water infrastructure.
