-- ====================================================================
-- Database Schema for Real-Time Water Quality Monitoring & Anomaly Detection
-- Database: water_quality_analytics
-- ====================================================================

CREATE DATABASE IF NOT EXISTS water_quality_analytics;
USE water_quality_analytics;

-- 1. Table for Raw Ingested Sensor Telemetry
CREATE TABLE IF NOT EXISTS sensor_readings (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp_raw VARCHAR(64) NOT NULL,
    recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    ground_truth_label VARCHAR(32) DEFAULT 'Normal',
    -- Stage 1: Raw Water Intake
    FIT101 DOUBLE,
    LIT101 DOUBLE,
    MV101 INT,
    P101 INT,
    P102 INT,
    -- Stage 2: Chemical Dosing
    AIT201 DOUBLE,
    AIT202 DOUBLE,
    AIT203 DOUBLE,
    FIT201 DOUBLE,
    MV201 INT,
    P201 INT,
    P202 INT,
    P203 INT,
    P204 INT,
    P205 INT,
    P206 INT,
    -- Stage 3: Ultrafiltration (UF)
    DPIT301 DOUBLE,
    FIT301 DOUBLE,
    LIT301 DOUBLE,
    MV301 INT,
    MV302 INT,
    MV303 INT,
    MV304 INT,
    P301 INT,
    P302 INT,
    -- Stage 4: Dechlorination & UV
    AIT401 DOUBLE,
    AIT402 DOUBLE,
    FIT401 DOUBLE,
    LIT401 DOUBLE,
    P401 INT,
    P402 INT,
    P403 INT,
    P404 INT,
    UV401 INT,
    -- Stage 5: Reverse Osmosis (RO)
    AIT501 DOUBLE,
    AIT502 DOUBLE,
    AIT503 DOUBLE,
    AIT504 DOUBLE,
    FIT501 DOUBLE,
    FIT502 DOUBLE,
    FIT503 DOUBLE,
    FIT504 DOUBLE,
    P501 INT,
    P502 INT,
    PIT501 DOUBLE,
    PIT502 DOUBLE,
    PIT503 DOUBLE,
    -- Stage 6: Backwash
    FIT601 DOUBLE,
    P601 INT,
    P602 INT,
    P603 INT,
    INDEX idx_recorded_at (recorded_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 2. Table for ML Model Predictions
CREATE TABLE IF NOT EXISTS ml_predictions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    reading_id BIGINT,
    timestamp_raw VARCHAR(64),
    predicted_label VARCHAR(16) NOT NULL,       -- 'Normal' or 'Attack'
    predicted_binary INT NOT NULL,              -- 0 or 1
    anomaly_probability DOUBLE NOT NULL,        -- Model confidence score [0.0 - 1.0]
    ground_truth_label VARCHAR(16) NOT NULL,    -- True label from dataset
    ground_truth_binary INT NULL,               -- True 0 or 1 (NULL if unlabelled stream)
    is_correct BOOLEAN NULL,                    -- True if prediction == ground truth (NULL if unlabelled)
    top_contributing_sensor VARCHAR(32),        -- Highest deviation sensor
    inference_latency_ms DOUBLE,                -- Execution time in ms
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_pred_time (created_at),
    INDEX idx_pred_label (predicted_label)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 3. Table for Stream Processed Metrics and Rolling Averages
CREATE TABLE IF NOT EXISTS processed_metrics (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    timestamp_raw VARCHAR(64),
    lit101_val DOUBLE,
    lit101_roll_avg DOUBLE,
    lit101_min DOUBLE,
    lit101_max DOUBLE,
    fit101_val DOUBLE,
    fit101_roll_avg DOUBLE,
    ait202_ph_val DOUBLE,
    ait202_ph_roll_avg DOUBLE,
    dpit301_val DOUBLE,
    dpit301_roll_avg DOUBLE,
    pit501_val DOUBLE,
    pit501_roll_avg DOUBLE,
    ait501_val DOUBLE,
    ait501_roll_avg DOUBLE,
    active_anomaly_count INT DEFAULT 0,
    system_health_score DOUBLE DEFAULT 100.0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_metrics_time (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 4. Table for Anomaly Alerts
CREATE TABLE IF NOT EXISTS anomaly_alerts (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    reading_id BIGINT,
    alert_level VARCHAR(16) NOT NULL,           -- 'INFO', 'WARNING', 'CRITICAL'
    stage VARCHAR(8) NOT NULL,                  -- 'P1', 'P2', 'P3', 'P4', 'P5', 'P6'
    sensor_name VARCHAR(32) NOT NULL,
    current_value DOUBLE NOT NULL,
    threshold_value DOUBLE,
    description TEXT NOT NULL,
    is_acknowledged BOOLEAN DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_alert_level (alert_level),
    INDEX idx_alert_time (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
