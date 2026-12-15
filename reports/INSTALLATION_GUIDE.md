# Installation and Environment Setup Guide

## Real-Time Water Quality Monitoring and Anomaly Detection Using Machine Learning
**Course:** Data Stream Analytics (DSA) | **Academic Year:** 2025–2026

---

## 1. System Requirements

### Hardware Requirements
- **Processor:** 64-bit multi-core CPU (Intel Core i5/i7/i9 or AMD Ryzen 5/7)
- **RAM:** Minimum 8 GB (16 GB recommended for continuous multi-process streaming)
- **Disk Space:** At least 20 GB free space (to store the SWaT dataset and logs)
- **Operating System:** Windows 10 / Windows 11 (64-bit)

### Software Prerequisites
1. **Python:** Version 3.10 to 3.13 (Anaconda or standalone 64-bit Python)
2. **Java Runtime:** Java JDK 11 or 17 (Required by Apache Kafka & Zookeeper)
3. **Database:** MySQL Community Server 8.0 (or higher)
4. **Streaming Broker:** Apache Kafka 3.x (with Apache Zookeeper)
5. **Web Browser:** Google Chrome, Microsoft Edge, or Mozilla Firefox

---

## 2. Python Environment Setup

### Option A: Using Conda (Recommended)
Open an Anaconda Prompt or Windows Terminal and run:

```powershell
# 1. Create a dedicated conda environment with Python 3.13
conda create -n swat_env python=3.13 -y

# 2. Activate the virtual environment
conda activate swat_env

# 3. Navigate to the project root directory
cd c:\Users\himas\Real_Time_Water_Quality_Analytics

# 4. Install all project dependencies
pip install -r requirements.txt
```

### Option B: Using Standard Python Virtual Environment (`venv`)
```powershell
# 1. Navigate to project root
cd c:\Users\himas\Real_Time_Water_Quality_Analytics

# 2. Create virtual environment
python -m venv venv

# 3. Activate the environment (Windows PowerShell)
.\venv\Scripts\Activate.ps1

# 4. Install dependencies
pip install -r requirements.txt
```

---

## 3. Apache Kafka Setup on Windows

### Step 1: Verify Java Installation
Open PowerShell and verify:
```powershell
java -version
```
Ensure Java 11 or 17 is returned. If not set, configure your `JAVA_HOME` environment variable:
```powershell
[System.Environment]::SetEnvironmentVariable('JAVA_HOME', 'C:\Program Files\Java\jdk-17', [System.EnvironmentVariableTarget]::Machine)
```

### Step 2: Download or Extract Kafka
Kafka can be placed in `C:\kafka`. Ensure the directory structure contains:
```
C:\kafka\
├── bin\
│   └── windows\
│       ├── zookeeper-server-start.bat
│       ├── kafka-server-start.bat
│       └── kafka-topics.bat
└── config\
    ├── zookeeper.properties
    └── server.properties
```

### Step 3: Configure Logs Path
Edit `C:\kafka\config\server.properties` to ensure Windows directory formatting:
```properties
log.dirs=C:/kafka/kafka-logs
zookeeper.connect=localhost:2181
listeners=PLAINTEXT://localhost:9092
```

---

## 4. MySQL Server 8.0 Setup

### Step 1: Start MySQL Service
Verify that the `MySQL80` service is running in Windows:
```powershell
# Check service status
Get-Service MySQL80

# If stopped, start the service
Start-Service MySQL80
```

### Step 2: Configure Environment Variables
Copy `.env.example` to `.env` in the project root:
```powershell
cp .env.example .env
```

Edit `.env` with your local MySQL credentials:
```ini
KAFKA_BOOTSTRAP_SERVERS=localhost:9092
KAFKA_TOPIC=swat_water_telemetry
KAFKA_GROUP_ID=swat_processor_group

MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_root_password
MYSQL_DATABASE=water_quality_analytics

USE_SQLITE_FALLBACK=true
REPLAY_INTERVAL=1.0
ROLLING_WINDOW_SIZE=20
```

> **Note on Portability:** If MySQL credentials are left blank or MySQL is temporarily unreachable, the application automatically activates its high-performance local SQLite engine (`water_quality_analytics.db`) without throwing errors.

### Step 3: Initialize Database Schema
Run the initialization script to automatically create `water_quality_analytics` and the required tables:
```powershell
python src/database/init_db.py
```

---

## 5. Verification Checklist

Run the automated test suite to confirm all libraries and layers communicate properly:
```powershell
python -m pytest tests/ -v
```
Ensure all 12 unit and integration tests pass successfully.
