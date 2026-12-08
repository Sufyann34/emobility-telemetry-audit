import numpy as np
import pandas as pd

rng = np.random.default_rng(42)

# 120 electric delivery vans, 6 true faulty packs (VAN-104 to VAN-109)
n_vans = 120
van_ids = [f"VAN-{i:03d}" for i in range(1, n_vans + 1)]
faulty_vans = {"VAN-104", "VAN-105", "VAN-106", "VAN-107", "VAN-108", "VAN-109"}
cold_route_vans = {f"VAN-{i:03d}" for i in range(10, 38)}  # 28 healthy vans on steep/cold routes

rows = []
base_time = pd.Timestamp("2025-11-01 06:00:00", tz="Europe/Berlin")

for van in van_ids:
    is_faulty = van in faulty_vans
    is_cold_heavy = van in cold_route_vans
    ambient_temp = rng.normal(-2.0, 2.5) if is_cold_heavy else rng.normal(11.0, 3.0)
    soc = rng.uniform(55.0, 92.0)

    # 180 telemetry windows per van (21,600 raw rows)
    for step in range(180):
        ts = base_time + pd.Timedelta(seconds=step * 30)

        # Operating state: 78% Driving, 12% DC_Charging, 10% Idle
        state = rng.choice(["Driving", "DC_Charging", "Idle"], p=[0.78, 0.12, 0.10])

        if state == "Driving":
            current_a = rng.normal(145.0, 25.0) if is_cold_heavy else rng.normal(95.0, 20.0)
            # Occasional regenerative braking pulse
            if rng.random() < 0.08:
                current_a = -rng.uniform(90.0, 160.0)
        elif state == "DC_Charging":
            current_a = -rng.uniform(180.0, 240.0)
        else:
            current_a = rng.normal(2.5, 0.8)

        # Base internal resistance (mOhm) rises naturally in cold weather, spikes in faulty packs
        cold_factor = max(0.0, (15.0 - ambient_temp) * 0.45)
        r_int_mohm = 18.0 + cold_factor + rng.normal(0, 0.6)
        if is_faulty:
            r_int_mohm += rng.uniform(8.5, 11.5)  # >40% degradation

        # Pack voltage (400V nominal architecture)
        ocv = 385.0 + (soc / 100.0) * 35.0
        pack_voltage_v = ocv - (current_a * (r_int_mohm / 1000.0)) + rng.normal(0, 0.25)

        # Module temperatures & cell-to-cell spread (delta_T)
        heat_load = abs(current_a) * (0.045 if is_faulty else 0.022)
        avg_cell_temp_c = max(ambient_temp + 4.0, 14.0 + heat_load + rng.normal(0, 0.8))
        max_cell_temp_c = avg_cell_temp_c + (
            rng.uniform(7.8, 11.2) if is_faulty else rng.uniform(1.2, 3.1)
        )

        # Inject realistic CAN-bus data quality defects
        # 1. NTC thermistor dropouts (-40C or 125C spikes) on ~1.5% of rows
        if rng.random() < 0.015:
            max_cell_temp_c = rng.choice([-40.0, 125.0])

        # 2. Missing voltage/current packets (~1.2%)
        if rng.random() < 0.012:
            pack_voltage_v = np.nan

        # 3. Voltage sensor overflow glitch (>600V) on ~0.5% of rows
        if rng.random() < 0.005:
            pack_voltage_v = 655.35

        rows.append({
            "telemetry_id": f"{van}-{step:04d}",
            "van_id": van,
            "timestamp": ts.isoformat(),
            "operating_state": state,
            "ambient_temp_c": round(ambient_temp, 2),
            "soc_pct": round(max(10.0, soc - step * 0.15), 2),
            "pack_current_a": round(current_a, 2),
            "pack_voltage_v": round(pack_voltage_v, 2) if not np.isnan(pack_voltage_v) else np.nan,
            "avg_cell_temp_c": round(avg_cell_temp_c, 2),
            "max_cell_temp_c": round(max_cell_temp_c, 2),
        })

df = pd.DataFrame(rows)

# 4. Inject 480 duplicate CAN frame retransmissions
dupes = df.sample(n=480, random_state=42)
df_raw = pd.concat([df, dupes], ignore_index=True).sample(frac=1.0, random_state=42)

df_raw.to_csv("fleet_telemetry_raw.csv", index=False)
print(f"Generated fleet_telemetry_raw.csv with {len(df_raw):,} rows across {n_vans} vans.")