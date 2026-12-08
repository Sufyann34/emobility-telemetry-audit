import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

df_clean = pd.read_csv("fleet_telemetry_clean.csv")
discharge = df_clean[df_clean["is_steady_discharge"]].copy()

# Naive operational alert: single-point thermal (>22C) or voltage sag (<398V) trigger
naive_flagged_vans = set(
    df_clean[(df_clean["max_cell_temp_c"] > 22.0) | (df_clean["pack_voltage_v"] < 398.0)]["van_id"].unique()
)

# Van-level aggregation on steady-state discharge windows
van_summary = (
    discharge.groupby("van_id", as_index=False)
    .agg(
        n_discharge_rows=("telemetry_id", "count"),
        mean_ambient_c=("ambient_temp_c", "mean"),
        mean_current_a=("pack_current_a", "mean"),
        mean_voltage_v=("pack_voltage_v", "mean"),
        mean_soc_pct=("soc_pct", "mean"),
        median_delta_t_c=("delta_t_c", "median"),
        p90_delta_t_c=("delta_t_c", lambda s: np.percentile(s, 90)),
    )
)

# Expected nominal voltage given SoC & discharge current, then compare against route peers
expected_nom_v = 385.0 + (van_summary["mean_soc_pct"] / 100.0) * 35.0 - (van_summary["mean_current_a"] * 0.020)
van_summary["voltage_deficit_v"] = (expected_nom_v - van_summary["mean_voltage_v"]).round(2)

van_summary["route_regime"] = np.where(van_summary["mean_ambient_c"] < 4.0, "Cold Route (<4°C)", "Mild Route (≥4°C)")
regime_baseline_deficit = van_summary.groupby("route_regime")["voltage_deficit_v"].transform("median")
van_summary["deficit_excess_pct"] = (
    ((van_summary["voltage_deficit_v"] - regime_baseline_deficit) / regime_baseline_deficit.abs().clip(lower=0.25))
    * 100.0
).round(1)

# True fault criteria: persistent cell-to-cell thermal spread (>6.5C) AND elevated voltage sag (>15% above route peers)
van_summary["true_fault_flag"] = (van_summary["median_delta_t_c"] > 6.5) & (van_summary["deficit_excess_pct"] > 15.0)
van_summary["naive_flag"] = van_summary["van_id"].isin(naive_flagged_vans)

true_fault_vans = van_summary[van_summary["true_fault_flag"]]["van_id"].tolist()
false_positive_naive = van_summary[van_summary["naive_flag"] & (~van_summary["true_fault_flag"])]

print("=== FLEET THERMAL & HEALTH DIAGNOSTIC ===")
print(f"Total vans evaluated:           {len(van_summary)}")
print(f"Naive alert flagged vans:       {int(van_summary['naive_flag'].sum())}")
print(f"True fault packs isolated:      {len(true_fault_vans)} -> {true_fault_vans}")
print(f"False-positive naive flags:     {len(false_positive_naive)} (avoided €{len(false_positive_naive)*1400:,} in teardowns)")
print("\nTop 10 vans by median cell-to-cell delta_T (C):")
print(
    van_summary.sort_values("median_delta_t_c", ascending=False)[
        [
            "van_id",
            "route_regime",
            "mean_ambient_c",
            "median_delta_t_c",
            "voltage_deficit_v",
            "deficit_excess_pct",
            "naive_flag",
            "true_fault_flag",
        ]
    ]
    .head(10)
    .to_string(index=False)
)

# Diagnostic plot
fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), dpi=150)

healthy_df = van_summary[~van_summary["true_fault_flag"]]
fault_df = van_summary[van_summary["true_fault_flag"]]

axes[0].scatter(
    healthy_df["mean_ambient_c"],
    healthy_df["median_delta_t_c"],
    c="#2B6CB0",
    alpha=0.75,
    edgecolors="white",
    linewidth=0.6,
    label=f"Healthy / Cold-Route Vans (n={len(healthy_df)})",
)
axes[0].scatter(
    fault_df["mean_ambient_c"],
    fault_df["median_delta_t_c"],
    c="#C53030",
    s=85,
    marker="D",
    edgecolors="black",
    linewidth=0.8,
    label=f"True Pack Faults (n={len(fault_df)})",
)
axes[0].axhline(6.5, color="#C53030", linestyle="--", linewidth=1.1, label="Thermal Spread Threshold (6.5°C)")
axes[0].set_title("Cell-to-Cell Spread (ΔT) vs. Ambient Temp", fontsize=11, fontweight="bold")
axes[0].set_xlabel("Mean Ambient Temperature (°C)")
axes[0].set_ylabel("Median Discharge ΔT (°C)")
axes[0].legend(loc="upper right", fontsize=8.5)
axes[0].grid(alpha=0.25)

axes[1].scatter(
    healthy_df["voltage_deficit_v"],
    healthy_df["deficit_excess_pct"],
    c="#2B6CB0",
    alpha=0.75,
    edgecolors="white",
    linewidth=0.6,
    label="Healthy / Cold-Route Vans",
)
axes[1].scatter(
    fault_df["voltage_deficit_v"],
    fault_df["deficit_excess_pct"],
    c="#C53030",
    s=85,
    marker="D",
    edgecolors="black",
    linewidth=0.8,
    label="True Pack Faults",
)
axes[1].axhline(15.0, color="#C53030", linestyle="--", linewidth=1.1, label="Excess Sag Threshold (+15%)")
axes[1].set_title("Load Voltage Deficit & Route-Normalized Excess", fontsize=11, fontweight="bold")
axes[1].set_xlabel("Discharge Voltage Deficit vs. Expected (V)")
axes[1].set_ylabel("Excess Deficit vs. Route Baseline (%)")
axes[1].legend(loc="upper left", fontsize=8.5)
axes[1].grid(alpha=0.25)

plt.suptitle("E-Mobility Telemetry Audit: Separating Cold-Route Load from True Pack Faults", fontsize=12.5, fontweight="bold")
plt.tight_layout()
plt.savefig("telemetry_fault_diagnosis.png", dpi=150)
print("Saved telemetry_fault_diagnosis.png")