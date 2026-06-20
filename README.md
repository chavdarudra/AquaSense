# AquaSense — Urban Water Leakage Detection Platform

AquaSense is a multi-tenant Software-as-a-Service (SaaS) platform designed for municipal water corporations and smart-city operators. It enables real-time auditing of Non-Revenue Water (NRW) losses and localizes underground pipeline leakages using SCADA integrations, bulk flow meters, consumer billing, and IoT acoustic/pressure sensors.

---

## 🌟 Key Features

1. **Multi-Protocol Ingestion**: Supports real-time streaming ingestion (Kafka/MQTT) and server-side HTTP REST fallback for sensor data.
2. **Water Balance & MNF Analysis**: Computes daily zonal water balance ($Input - Billed = NRW\ Loss$) and performs nightly Minimum Night Flow (MNF) baseline audits.
3. **ML-Powered Anomaly Detection**: Employs `scikit-learn` Isolation Forest for pressure anomaly detection and computes a composite Leak Probability Score (0-100).
4. **Alerting & Work Order Triage**: Generates alerts, manages state (Acknowledge, Snooze, Dismiss), auto-escalates critical alerts, and logs resolution outcomes.
5. **GIS Operations Dashboard**: Leaflet Map displaying color-coded leak score zones, active alerts, sensors, meters, and pipe segments in an immersive dark theme.
6. **Multi-Tenancy Isolation**: Enforces strict database-level isolation via PostgreSQL Row Level Security (RLS) policies.

---

## 🏗️ Architecture & Technology Stack

* **Frontend**: React 19+, TypeScript, Vite, TailwindCSS, Leaflet GIS, Recharts.
* **Backend**: FastAPI 0.138+, Pydantic v2, SQLAlchemy 2.0 (Async), Celery, Redis 8+.
* **Database**: PostgreSQL 17 + PostGIS 3.4 (geospatial) + TimescaleDB 2.16 (time-series hypertable).
* **Ingestion Streaming**: Apache Kafka.
* **ML Core**: `scikit-learn` (Isolation Forest), `prophet`, `statsmodels`.

---

## 📂 Project Structure

```
backend/
  alembic/       # Database migrations
  api/          # REST endpoints (auth, zones, readings, alerts, work orders)
  auth/         # Token validation, Direct Bcrypt hashing, dependency injection
  middleware/   # Redis rate-limiting (NFR-014)
  models/       # SQLAlchemy 2.0 schemas & session lifecycle RLS transaction hooks
  schemas/      # Pydantic v2 validation structures
  services/     # Ingestion & business workflow logic
  analytics/    # NRW calculations & MNF baseline algorithms
  workers/      # Celery task definitions
  tests/        # Pytest suite

frontend/
  src/
    components/ # AlertsPanel, LossCalculator
    maps/       # GIS Leaflet Map mapping zones and devices
    pages/      # Dashboard page
    store/      # Zustand auth state store

ml/
  anomaly_detection/ # Isolation Forest model wrapper
  leak_scoring/      # Composite 0-100 scoring algorithm
  synthetic_data.py  # Diurnal telemetry generator
```

---

## ⚙️ Running Locally (Development)

### 1. Prerequisites
* Python 3.13 (or 3.11/3.12)
* PostgreSQL 17 with PostGIS 3.4 and TimescaleDB 2.16 installed locally, or Docker.

### 2. Configure Environment
Copy `.env.example` to `.env` and adjust the variables:
```bash
cp .env.example .env
```

### 3. Setup Virtual Environment & Install Packages
```bash
python -m venv .venv
# On Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# On Linux/macOS:
source .venv/bin/activate

pip install -r backend/requirements.txt
```

### 4. Running Migrations (Alembic)
Verify and render the schema SQL offline:
```bash
cd backend
alembic -c alembic.ini upgrade head --sql
```
Apply migrations online (once a PostgreSQL database is running):
```bash
alembic -c alembic.ini upgrade head
```

### 5. Running Automated Pytests
To run all backend and ML tests:
```bash
$env:PYTHONPATH="."  # Windows PowerShell
# or export PYTHONPATH="." (Linux/macOS)
pytest
```

---

## 🐳 Containerized Deployment (Docker Compose)

The easiest way to spin up the entire production-ready AquaSense stack is utilizing Docker Compose:

```bash
docker-compose up --build
```

This starts:
1. **aquasense-db**: TimescaleDB + PostGIS database container on port `5432`.
2. **aquasense-redis**: Redis cache and Celery broker on port `6379`.
3. **aquasense-zookeeper** & **aquasense-kafka**: Event streaming pipeline.
4. **aquasense-api**: FastAPI server running on `http://localhost:8000`.
5. **aquasense-worker**: Celery worker listening for analytics jobs.
6. **aquasense-frontend**: React GIS dashboard running on `http://localhost:80`.

---

## 🔒 Row-Level Security (RLS) & Multi-Tenancy

Each tenant (municipal region) is strictly isolated using PostgreSQL RLS policies:
1. Every table (except `tenants`) has a `tenant_id` column.
2. We enable RLS and force it using:
   ```sql
   ALTER TABLE table_name ENABLE ROW LEVEL SECURITY;
   ALTER TABLE table_name FORCE ROW LEVEL SECURITY;
   ```
3. A security policy is created:
   ```sql
   CREATE POLICY tenant_isolation ON table_name
     USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::UUID);
   ```
4. On every database session transaction, the backend sets this session context variable dynamically:
   ```python
   # inside backend/models/session.py event listener
   connection.exec_driver_sql("SET LOCAL app.current_tenant_id = %s", (str(tenant_id),))
   ```
This guarantees that **no cross-tenant data leaks** can occur, even if a developer forgets to add a `WHERE tenant_id = ...` filter in the code.
