# E-Mobility Telemetry Audit: Battery Thermal Derating & Pack Fault Isolation

## Executive Summary
An operational surge in battery thermal and voltage alerts across 120 electric delivery vans threatened winter route reliability and risked unnecessary €1,400-per-van pack teardowns. By auditing raw CAN-bus telemetry, filtering sensor dropouts, isolating steady-state positive discharge windows (`Driving` with `pack_current_a > 40 A`), and normalizing voltage deficit against ambient temperature regimes, this analysis separates **6 true pack-health anomalies** (`VAN-104` to `VAN-109`) from cold-route and single-point threshold noise.

## Pipeline & Key Findings

### 1. Telemetry Quality Audit (`01_telemetry_audit.py`)
* **Raw Ingestion:** `22,080` telemetry rows across `120` vans (`21,600` unique windows + `480` duplicate CAN frame retransmissions).
* **Sensor & Frame Cleaning:** Removed `480` duplicate frames, flagged/filtered `350` cell-temperature dropouts (`-40°C` / `125°C` thermistor spikes) and `388` voltage defects (`655.35V` overflow or missing values), and normalized timestamps to `Europe/Berlin`.
* **Clean Dataset:** `20,871` clean telemetry rows, including `14,930` steady-state discharge windows (`delta_t_c = max_cell_temp_c - avg_cell_temp_c`).

### 2. Root-Cause & Regime Analysis (`02_efficiency_root_cause.py`)
* **Naive Single-Point Alert (`max_cell_temp_c > 22°C` or `pack_voltage_v < 398V`):** Flagged `114` vans, creating `108` potential false-positive teardown candidates at a naive exposure of `€151,200`.
* **True Pack Fault Isolation (`median_delta_t_c > 6.5°C` & `deficit_excess_pct > 15.0%`):** Isolated **6 vans** (`VAN-104`, `VAN-105`, `VAN-106`, `VAN-107`, `VAN-108`, `VAN-109`) with persistent cell-to-cell temperature spread (`9.28°C`–`9.81°C` median `ΔT`) and elevated load voltage deficit (`17.6%`–`25.0%` above route peers), while cold-route vans (`<4°C` mean ambient) stayed around `2.35°C–2.39°C` median `ΔT`.

![Telemetry Fault Diagnosis](telemetry_fault_diagnosis.png)

## How to Run
```bash
python3 generate_data.py
python3 01_telemetry_audit.py
python3 02_efficiency_root_cause.py