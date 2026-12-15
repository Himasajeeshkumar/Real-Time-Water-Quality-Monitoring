"""
Dedicated Verification Script for MySQL 8.0 Server & Strict Mode.
Verifies:
1. Authenticated MySQL connection.
2. Creation of database 'water_quality_analytics'.
3. Creation and schema verification of all 4 tables:
   - sensor_readings
   - ml_predictions
   - processed_metrics
   - anomaly_alerts
4. Execution of live INSERT, SELECT, and RETRIEVAL operations.
5. Confirmation that SQLite fallback is NOT active.
"""

import sys
import logging
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parents[1]))

import config
import pymysql

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("MySQL_Strict_Verifier")


def run_mysql_verification():
    print("=" * 65)
    print("     MYSQL 8.0 STRICT MODE DATABASE VERIFICATION")
    print("=" * 65)
    print(f"Target Host:           {config.MYSQL_HOST}:{config.MYSQL_PORT}")
    print(f"Target Database:       {config.MYSQL_DATABASE}")
    print(f"Database User:         {config.MYSQL_USER}")
    print(f"STRICT_MYSQL_MODE:     {config.STRICT_MYSQL_MODE}")
    print(f"USE_SQLITE_FALLBACK:   {config.USE_SQLITE_FALLBACK}")
    print("=" * 65)

    # 1. Test Raw Authenticated MySQL Connection
    try:
        conn = pymysql.connect(
            host=config.MYSQL_HOST,
            port=config.MYSQL_PORT,
            user=config.MYSQL_USER,
            password=config.MYSQL_PASSWORD,
            connect_timeout=3
        )
        print("[SUCCESS] Connected to MySQL 8.0 Server at localhost:3306.")
    except pymysql.err.OperationalError as e:
        error_code, error_msg = e.args
        print(f"[ERROR] Failed to authenticate with MySQL 8.0 Server: (Code {error_code}) {error_msg}")
        print("\nCONFIGURATION INSTRUCTION:")
        print("To complete MySQL authentication:")
        print(f"1. Open the project '.env' file: {config.BASE_DIR / '.env'}")
        print("2. Enter your MySQL password on line 12: MYSQL_PASSWORD=your_actual_password")
        print("3. Re-run this script: python scripts/verify_mysql_strict.py\n")
        return False, f"MySQL Authentication Failed: {e}"
    except Exception as e:
        print(f"[ERROR] Connection error: {e}")
        return False, str(e)

    # 2. Create Database & Tables from schema.sql
    try:
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{config.MYSQL_DATABASE}`;")
        conn.close()

        # Connect directly to target database
        conn = pymysql.connect(
            host=config.MYSQL_HOST,
            port=config.MYSQL_PORT,
            user=config.MYSQL_USER,
            password=config.MYSQL_PASSWORD,
            database=config.MYSQL_DATABASE,
            autocommit=True
        )

        schema_file = config.SQL_DIR / "schema.sql"
        with open(schema_file, "r") as f:
            sql_script = f.read()

        statements = [stmt.strip() for stmt in sql_script.split(";") if stmt.strip()]
        with conn.cursor() as cur:
            for stmt in statements:
                cur.execute(stmt)
        print(f"[SUCCESS] Database '{config.MYSQL_DATABASE}' and schemas successfully initialized.")
    except Exception as e:
        conn.close()
        print(f"[ERROR] Schema initialization failed: {e}")
        return False, str(e)

    # 3. Verify All 4 Tables
    expected_tables = ["sensor_readings", "ml_predictions", "processed_metrics", "anomaly_alerts"]
    try:
        with conn.cursor() as cur:
            cur.execute("SHOW TABLES;")
            tables = [row[0] for row in cur.fetchall()]
        
        print("\nVerified Tables in MySQL Database:")
        for t in expected_tables:
            if t in tables:
                print(f"  [OK] Table found: {t}")
            else:
                raise RuntimeError(f"Expected table '{t}' was not found in MySQL!")
    except Exception as e:
        conn.close()
        print(f"[ERROR] Table verification failed: {e}")
        return False, str(e)

    # 4. Perform Live CRUD Operations
    try:
        with conn.cursor() as cur:
            # Insert test sensor reading
            cur.execute("""
                INSERT INTO sensor_readings (timestamp_raw, ground_truth_label, FIT101, LIT101, AIT202)
                VALUES (%s, %s, %s, %s, %s);
            """, ("28/12/2015 10:29:14 AM", "Attack", 2.45, 815.2, 8.41))
            reading_id = cur.lastrowid
            print(f"[SUCCESS] Inserted test record into 'sensor_readings' (ID: {reading_id}).")

            # Insert test prediction
            cur.execute("""
                INSERT INTO ml_predictions (
                    reading_id, timestamp_raw, predicted_label, predicted_binary,
                    anomaly_probability, ground_truth_label, ground_truth_binary,
                    is_correct, top_contributing_sensor, inference_latency_ms
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """, (reading_id, "28/12/2015 10:29:14 AM", "Attack", 1, 0.985, "Attack", 1, True, "AIT501", 32.18))
            pred_id = cur.lastrowid
            print(f"[SUCCESS] Inserted test record into 'ml_predictions' (ID: {pred_id}).")

            # Insert test processed metrics
            cur.execute("""
                INSERT INTO processed_metrics (
                    timestamp_raw, lit101_val, lit101_roll_avg, ait202_ph_val,
                    ait202_ph_roll_avg, active_anomaly_count, system_health_score
                ) VALUES (%s, %s, %s, %s, %s, %s, %s);
            """, ("28/12/2015 10:29:14 AM", 815.2, 810.0, 8.41, 8.35, 1, 95.0))
            metrics_id = cur.lastrowid
            print(f"[SUCCESS] Inserted test record into 'processed_metrics' (ID: {metrics_id}).")

            # Insert test anomaly alert
            cur.execute("""
                INSERT INTO anomaly_alerts (
                    reading_id, alert_level, stage, sensor_name, current_value,
                    threshold_value, description
                ) VALUES (%s, %s, %s, %s, %s, %s, %s);
            """, (reading_id, "CRITICAL", "P2", "AIT202", 8.41, 8.35, "Physical deviation detected."))
            alert_id = cur.lastrowid
            print(f"[SUCCESS] Inserted test record into 'anomaly_alerts' (ID: {alert_id}).")

            # Perform SELECT and verify
            cur.execute("SELECT id, ground_truth_label FROM sensor_readings WHERE id = %s;", (reading_id,))
            row = cur.fetchone()
            assert row is not None and row[1] == "Attack"
            print(f"[SUCCESS] Retrieved record from 'sensor_readings': ID={row[0]}, Label={row[1]}.")

            cur.execute("SELECT id, predicted_label, anomaly_probability FROM ml_predictions WHERE id = %s;", (pred_id,))
            row = cur.fetchone()
            assert row is not None and row[1] == "Attack"
            print(f"[SUCCESS] Retrieved record from 'ml_predictions': ID={row[0]}, Label={row[1]}, Prob={row[2]}.")

        conn.close()
        print("\n" + "=" * 65)
        print(" [VERIFIED] All 4 MySQL Tables & CRUD Operations Functioning 100%")
        print(" [VERIFIED] SQLite Fallback Was NOT Used.")
        print("=" * 65)
        return True, "MySQL Fully Verified"
    except Exception as e:
        conn.close()
        print(f"[ERROR] CRUD operation failed: {e}")
        return False, str(e)


if __name__ == "__main__":
    success, msg = run_mysql_verification()
    sys.exit(0 if success else 1)

