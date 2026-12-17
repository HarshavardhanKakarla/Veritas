# Veritas — ROS 2 Warehouse Inventory Auditor

[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![ROS 2](https://img.shields.io/badge/ROS_2-Humble-22314E.svg)](https://docs.ros.org/en/humble/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688.svg)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB.svg)](https://react.dev/)

**Veritas** is an end-to-end autonomous warehouse inventory auditing system built on **ROS 2 Humble**, **Gazebo Fortress**, **Nav2**, **Multi-Modal Computer Vision**, **FastAPI + PostgreSQL**, and a **React + TypeScript** live operations dashboard.

An Autonomous Mobile Robot (AMR) equipped with 2D LiDAR, IMU, and mast-mounted dual RGB-D cameras navigates warehouse aisles, pauses at rack inspection waypoints, identifies SKUs via **YOLOv8 + QR/Barcode + PaddleOCR + Depth occupancy**, compares observations against expected WMS inventory, and flags discrepancies in real time.

---

## System Architecture

```mermaid
flowchart LR
    subgraph Sim["Gazebo Fortress Simulation"]
        GZ["Warehouse World + AMR Sensors"]
    end

    subgraph ROS2["ROS 2 Humble Stack"]
        NAV["Nav2 + AMCL + EKF"]
        MGR["warehouse_nav_manager"]
        SCAN["inventory_scanner_node"]
        PERC["product_recognition_node\n(YOLO + QR + OCR + Depth)"]
        AUDIT["audit_engine_node"]
        SYNC["db_sync_node\n(SQLite Offline Buffer)"]
        BRIDGE["dashboard_bridge_node"]
    end

    subgraph Backend["Backend & UI"]
        API["FastAPI + WebSocket Hub"]
        PG[("PostgreSQL / SQLite")]
        UI["React Operations Dashboard"]
    end

    GZ <-->|ros_gz_bridge| NAV
    GZ -->|RGB-D / LiDAR| SCAN
    MGR -->|NavigateToPose| NAV
    MGR -->|Trigger Scan| SCAN
    SCAN -->|RGB-D Burst| PERC
    PERC -->|SlotObservation| AUDIT
    AUDIT <-->|GetExpectedInventory| SYNC
    AUDIT -->|AuditDiscrepancy| SYNC
    SYNC <-->|REST| API
    API <--> PG
    BRIDGE -->|Pose + Annotated Stream| API
    API -->|WebSocket + Reports| UI
```

---

## Key Capabilities

- **Autonomous Warehouse Navigation (`wh_auditor_nav`)**: `robot_localization` EKF + AMCL localization, Nav2 `RegulatedPurePursuitController` tuned for narrow aisles, and a waypoint mission manager (`warehouse_nav_manager`) with dwell-and-capture synchronization.
- **Multi-Modal Perception (`wh_auditor_perception`)**:
  - Synchronized RGB-D burst capture (`message_filters.ApproximateTimeSynchronizer`).
  - **YOLOv8** object detection + **pyzbar** QR/barcode decoding + **PaddleOCR** label recognition (`SKU-*` regex validation).
  - Depth-based shelf occupancy estimation (`%` volume occupied).
  - Composite confidence scoring combining detection, ID match, temporal stability, and view quality.
- **Discrepancy Engine & Offline-Resilient Sync (`wh_auditor_audit`)**:
  - Classifies `MISSING_ITEM`, `SURPLUS_ITEM`, `WRONG_PLACEMENT`, `UNIDENTIFIED_OBJECT`, and `LOW_CONFIDENCE_REVIEW`.
  - `db_sync_node` buffers events in a local SQLite queue if the backend is temporarily unreachable.
- **FastAPI Backend & Reporting (`backend/`)**:
  - REST API for slots, audit runs, observations, discrepancies, and triage resolution.
  - Real-time WebSocket telemetry hub (`/ws/telemetry`).
  - One-click **PDF** (ReportLab) and **CSV** audit report export.
- **Live Operations Dashboard (`dashboard/`)**:
  - Interactive 2D warehouse map with live AMR pose & heading, color-coded shelf statuses, live annotated camera feed, discrepancy triage queue, and audit history.

---

## Repository Structure

```text
Veritas/
├── backend/                     # FastAPI API, SQLAlchemy models, PDF/CSV report generator & pytest suite
├── dashboard/                   # React + TypeScript + Vite live monitoring UI
├── docker/                      # Dockerfile.ros2 & docker-compose.yml (Postgres + Backend + Dashboard + ROS 2)
├── ros2_ws/src/
│   ├── wh_auditor_interfaces/   # Custom .msg, .srv, .action definitions
│   ├── wh_auditor_description/  # URDF/Xacro AMR with mast & dual RGB-D cameras + 2D LiDAR
│   ├── wh_auditor_gazebo/       # Gazebo Fortress 3-aisle warehouse world & pallet racks
│   ├── wh_auditor_nav/          # Nav2 & EKF configs + warehouse_nav_manager
│   ├── wh_auditor_perception/   # inventory_scanner_node & product_recognition_node
│   ├── wh_auditor_audit/        # audit_engine_node, db_sync_node & dashboard_bridge_node
│   └── wh_auditor_bringup/      # sim.launch.py & audit.launch.py
├── scripts/
│   ├── generate_sku_models.py   # Procedural SDF box + QR/OCR label texture generator
│   ├── seed_database.py         # Seeds catalog, shelf slots, and expected inventory
│   └── simulate_audit_run.py    # Mock AMR telemetry & perception simulator (runs without Gazebo)
├── LICENSE
└── README.md
```

---

## Quick Start

### Option A: Local Backend + Dashboard + Mock Robot (Windows / macOS / Linux)
Test the full API, discrepancy pipeline, live map, and PDF/CSV reports without installing ROS 2 or Gazebo:

1. **Start the FastAPI Backend & Seed Database:**
   ```bash
   cd backend
   python -m venv .venv
   # Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   python ../scripts/seed_database.py --db-url sqlite:///./veritas.db
   uvicorn app.main:app --reload --port 8000
   ```

2. **Start the React Dashboard:**
   ```bash
   cd dashboard
   npm install
   npm run dev
   ```
   Open `http://localhost:5173`.

3. **Run the Mock AMR Simulator:**
   ```bash
   python scripts/simulate_audit_run.py --backend-url http://localhost:8000
   ```

### Option B: Full ROS 2 Humble + Gazebo Fortress Stack (Linux / WSL2 + Docker)
```bash
# 1. Generate textured SDF SKU models
python3 scripts/generate_sku_models.py

# 2. Launch PostgreSQL, Backend, Dashboard, and ROS 2 + Gazebo
cd docker
docker compose up --build
```

---

## Running Tests

```bash
cd backend
pytest -v
```

```bash
cd dashboard
npm run build
```

---

## License

This project is licensed under the **Apache License 2.0** — see [LICENSE](LICENSE) for details.
