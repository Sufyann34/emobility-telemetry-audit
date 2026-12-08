import numpy as np
import pandas as pd

df_raw = pd.read_csv("fleet_telemetry_raw.csv")
raw_rows = len(df_raw)

# 1. Deduplicate retransmitted CAN frames by telemetry_id
df = df_raw.drop_duplicates(subset=["telemetry_id"], keep="first").copy()
dedup_rows = len(df)

# 2. Parse and normalize timestamps to Europe/Berlin
df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert("Europe/Berlin")
df = df.sort_values(["van_id", "timestamp"]).reset_index(drop=True)

# 3. Audit sensor range & missingness defects
valid_temp_mask = df["max_cell_temp_c"].between(-25.0, 75.0) & df["avg_cell_temp_c"].between(-25.0, 75.0)
valid_volt_mask = df["pack_voltage_v"].notna() & df["pack_voltage_v"].between(250.0, 500.0)
valid_curr_mask = df["pack_current_a"].notna() & df["pack_current_a"].between(-350.0, 350.0)

temp_dropouts = int((~valid_temp_mask).sum())
volt_defects = int((~valid_volt_mask).sum())
curr_defects = int((~valid_curr_mask).sum())

df_clean = df[valid_temp_mask & valid_volt_mask & valid_curr_mask].copy()

# 4. Compute cell-to-cell thermal spread (delta_T) & steady-state driving mask
df_clean["delta_t_c"] = (df_clean["max_cell_temp_c"] - df_clean["avg_cell_temp_c"]).round(2)

# Steady-state positive discharge windows (excludes regen braking < 0 A, charging, and idle)
df_clean["is_steady_discharge"] = (
    (df_clean["operating_state"] == "Driving")
    & (df_clean["pack_current_a"] > 40.0)
)

df_clean.to_csv("fleet_telemetry_clean.csv", index=False)

print("=== TELEMETRY AUDIT SUMMARY ===")
print(f"Raw rows:              {raw_rows:,}")
print(f"After deduplication:   {dedup_rows:,} (-{raw_rows - dedup_rows} duplicates)")
print(f"Temp dropouts flag:   {temp_dropouts:,}")
print(f"Voltage defects flag:  {volt_defects:,}")
print(f"Current defects flag:  {curr_defects:,}")
print(f"Clean telemetry rows:  {len(df_clean):,}")
print(f"Steady discharge rows: {int(df_clean['is_steady_discharge'].sum()):,}")