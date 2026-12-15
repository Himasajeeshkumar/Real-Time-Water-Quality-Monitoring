# Database Schema Documentation

## Real-Time Water Quality Monitoring & Anomaly Detection
**Database Name:** `water_quality_analytics`  
**Storage Engine:** InnoDB | **Character Set:** `utf8mb4`  
**ORM / Connector:** PyMySQL / MySQL-Connector-Python (with SQLite fallback)

---

## 1. Relational Architecture & Normalization

The database architecture is designed according to **Third Normal Form (3NF)** principles to decouple high-frequency raw telemetry ingestion from analytical predictions and operational alerts:

```
┌─────────────────────────────────┐
│         sensor_readings         │ ◄── Raw physical telemetry from SWaT stages
└────────────────┬────────────────┘
                 │ (reading_id)
                 ├──────────────────────────────┐
                 ▼                              ▼
┌─────────────────────────────────┐  ┌──────────────────────────────────┐
│          ml_predictions         │  │          anomaly_alerts          │
│  (Predictions, Confidence, MS)  │  │   (Severity, Stage, Root-Cause)  │
└─────────────────────────────────┘  └──────────────────────────────────┘

┌─────────────────────────────────┐
│        processed_metrics        │ ◄── Rolling averages, min/max & health score
└─────────────────────────────────┘
```

---

## 2. Table Specifications

### Table 1: `sensor_readings`
Stores raw multi-stage sensor and actuator values ingested at line rate.

| Column Name | Data Type | Constraint | Description |
|---|---|---|---|
| `id` | BIGINT | PRIMARY KEY, AUTO_INCREMENT | Unique reading identifier |
| `timestamp_raw` | VARCHAR(64) | NOT NULL | Raw timestamp string from SCADA |
| `recorded_at` | DATETIME | DEFAULT CURRENT_TIMESTAMP | Ingestion timestamp |
| `ground_truth_label` | VARCHAR(32) | DEFAULT 'Normal' | Original label from SWaT dataset |
| **Stage 1 (P1)** | | | |
| `FIT101` | DOUBLE | NULL | Inflow flow meter (m³/h) |
| `LIT101` | DOUBLE | NULL | Raw water tank level (mm) |
| `MV101` | INT | NULL | Motorized inlet valve status (0/1/2) |
| `P101`, `P102` | INT | NULL | Raw water feed pumps (1=Off, 2=On) |
| **Stage 2 (P2)** | | | |
| `AIT201` | DOUBLE | NULL | Raw water electrical conductivity (µS/cm) |
| `AIT202` | DOUBLE | NULL | Chemical dosing pH value (0.0 - 14.0) |
| `AIT203` | DOUBLE | NULL | Oxidation-reduction potential / ORP (mV) |
| `FIT201` | DOUBLE | NULL | Chemical dosing water flow rate (m³/h) |
| `MV201` | INT | NULL | Chemical dosing motorized valve |
| `P201` to `P206` | INT | NULL | Chemical dosing pump actuator states |
| **Stage 3 (P3)** | | | |
| `DPIT301` | DOUBLE | NULL | Ultrafiltration membrane differential pressure (kPa) |
| `FIT301` | DOUBLE | NULL | Ultrafiltration feed flow (m³/h) |
| `LIT301` | DOUBLE | NULL | Ultrafiltration feed tank level (mm) |
| `MV301` to `MV304` | INT | NULL | Ultrafiltration motorized valves |
| `P301`, `P302` | INT | NULL | Ultrafiltration feed pumps |
| **Stage 4 (P4)** | | | |
| `AIT401`, `AIT402` | DOUBLE | NULL | Chlorine & dissolved chemical sensors |
| `FIT401` | DOUBLE | NULL | UV dechlorinator flow rate (m³/h) |
| `LIT401` | DOUBLE | NULL | Reverse osmosis feed water tank level (mm) |
| `P401` to `P404` | INT | NULL | Dechlorination pumps |
| `UV401` | INT | NULL | Ultraviolet disinfection unit state |
| **Stage 5 (P5)** | | | |
| `AIT501` to `AIT504` | DOUBLE | NULL | Reverse osmosis total dissolved solids & conductivity |
| `FIT501` to `FIT504` | DOUBLE | NULL | Reverse osmosis permeate and reject flow meters |
| `P501`, `P502` | INT | NULL | High-pressure reverse osmosis pumps |
| `PIT501` to `PIT503` | DOUBLE | NULL | Reverse osmosis feed and membrane backpressures (bar) |
| **Stage 6 (P6)** | | | |
| `FIT601` | DOUBLE | NULL | Membrane backwash water flow rate (m³/h) |
| `P601` to `P603` | INT | NULL | Backwash and clean-in-place pumps |

**Indexes:**
- `idx_recorded_at` on `recorded_at` for high-throughput range filtering.

---

### Table 2: `ml_predictions`
Records live machine learning inference results and performance benchmarks.

| Column Name | Data Type | Constraint | Description |
|---|---|---|---|
| `id` | BIGINT | PRIMARY KEY, AUTO_INCREMENT | Prediction event record ID |
| `reading_id` | BIGINT | FOREIGN KEY (`sensor_readings.id`) | Reference to ingested telemetry record |
| `timestamp_raw` | VARCHAR(64) | NULL | Ingested SCADA timestamp |
| `predicted_label` | VARCHAR(16) | NOT NULL | Model prediction (`'Normal'` or `'Attack'`) |
| `predicted_binary` | INT | NOT NULL | Integer label (`0` = Normal, `1` = Attack) |
| `anomaly_probability` | DOUBLE | NOT NULL | Model confidence score in range `[0.0, 1.0]` |
| `ground_truth_label` | VARCHAR(16) | NOT NULL | True label from SWaT benchmark dataset |
| `ground_truth_binary` | INT | NOT NULL | True binary class (`0` or `1`) |
| `is_correct` | BOOLEAN | NOT NULL | True if predicted label equals ground truth |
| `top_contributing_sensor` | VARCHAR(32) | NULL | Sensor exhibiting largest deviation |
| `inference_latency_ms` | DOUBLE | NULL | Wall-clock inference time in milliseconds |
| `created_at` | DATETIME | DEFAULT CURRENT_TIMESTAMP | Record creation timestamp |

**Indexes:**
- `idx_pred_time` on `created_at`
- `idx_pred_label` on `predicted_label`

---

### Table 3: `processed_metrics`
Maintains real-time sliding window statistical moments and system health indices.

| Column Name | Data Type | Description |
|---|---|---|
| `id` | BIGINT (PK) | Auto-incrementing metrics ID |
| `timestamp_raw` | VARCHAR(64) | Corresponding SCADA timestamp |
| `lit101_val` | DOUBLE | Current raw water tank level (mm) |
| `lit101_roll_avg` | DOUBLE | 20-period rolling average of LIT101 |
| `lit101_min`, `lit101_max` | DOUBLE | Minimum and maximum LIT101 in active window |
| `fit101_val` | DOUBLE | Current raw water inflow (m³/h) |
| `fit101_roll_avg` | DOUBLE | 20-period rolling average of FIT101 |
| `ait202_ph_val` | DOUBLE | Current Stage 2 chemical pH reading |
| `ait202_ph_roll_avg` | DOUBLE | 20-period rolling average of pH |
| `dpit301_val`, `dpit301_roll_avg`| DOUBLE | Stage 3 UF differential pressure and rolling mean |
| `pit501_val`, `pit501_roll_avg` | DOUBLE | Stage 5 RO high pressure and rolling mean |
| `ait501_val`, `ait501_roll_avg` | DOUBLE | Stage 5 RO TDS conductivity and rolling mean |
| `active_anomaly_count` | INT | Number of attack predictions in active window |
| `system_health_score` | DOUBLE | Dynamic health index in range `[0.0, 100.0%]` |
| `created_at` | DATETIME | Insertion timestamp |

---

### Table 4: `anomaly_alerts`
Logs operational alerts dispatched to SCADA operators upon attack or threshold breach.

| Column Name | Data Type | Description |
|---|---|---|
| `id` | BIGINT (PK) | Unique alert identifier |
| `reading_id` | BIGINT | Referenced sensor reading |
| `alert_level` | VARCHAR(16) | Severity rank: `'INFO'`, `'WARNING'`, or `'CRITICAL'` |
| `stage` | VARCHAR(8) | Physical stage: `'P1'`, `'P2'`, `'P3'`, `'P4'`, `'P5'`, `'P6'` |
| `sensor_name` | VARCHAR(32) | Anomalous sensor ID (e.g. `LIT101`, `AIT202`) |
| `current_value` | DOUBLE | Observed telemetry value |
| `threshold_value` | DOUBLE | Rolling mean or physical limit breached |
| `description` | TEXT | Diagnostic description and root cause |
| `is_acknowledged` | BOOLEAN | Operator acknowledgment flag (Default: `FALSE`) |
| `created_at` | DATETIME | Timestamp of alert generation |

---

## 3. Useful Analytical SQL Queries

### Query 1: Real-Time Anomaly Rate
```sql
SELECT 
    COUNT(*) AS total_samples,
    SUM(CASE WHEN predicted_binary = 1 THEN 1 ELSE 0 END) AS detected_attacks,
    ROUND((SUM(CASE WHEN predicted_binary = 1 THEN 1 ELSE 0 END) / COUNT(*)) * 100, 2) AS attack_rate_pct,
    ROUND(AVG(inference_latency_ms), 3) AS avg_latency_ms
FROM ml_predictions;
```

### Query 2: Active Critical Alerts Grouped by Stage
```sql
SELECT 
    stage,
    sensor_name,
    alert_level,
    COUNT(*) AS alert_count,
    MAX(created_at) AS last_triggered
FROM anomaly_alerts
WHERE alert_level = 'CRITICAL'
GROUP BY stage, sensor_name, alert_level
ORDER BY alert_count DESC;
```

### Query 3: Multi-Sensor Rolling Averages vs Instantaneous Readings
```sql
SELECT 
    timestamp_raw,
    lit101_val,
    lit101_roll_avg,
    fit101_val,
    fit101_roll_avg,
    ait202_ph_val,
    ait202_ph_roll_avg,
    system_health_score
FROM processed_metrics
ORDER BY id DESC
LIMIT 50;
```
