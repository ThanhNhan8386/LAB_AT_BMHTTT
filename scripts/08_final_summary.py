
from pathlib import Path
import pandas as pd
import json

ROOT = Path(__file__).resolve().parents[1]

RESULTS = ROOT / "results/raw"

OUTPUT = ROOT / "results/final_summary"

OUTPUT.mkdir(parents=True, exist_ok=True)

runs = sorted(
    p for p in RESULTS.glob("experiment_*")
    if (p / "completed.json").exists()
)

if not runs:
    raise SystemExit("No completed experiment found")

run = runs[-1]

recovery = pd.read_csv(
    run / "recovery_metrics.csv"
)

backup = pd.read_csv(
    run / "backup_metrics.csv"
)

print("=" * 75)
print("RANSOMWARE RECOVERY - FINAL RESULTS")
print("=" * 75)

print("Experiment:", run.name)
print("Recovery trials:", len(recovery))
print("Backup trials:", len(backup))

print("\nSTATUS DISTRIBUTION")
print(recovery["status"].value_counts())

# ==========================================
# 1. BACKUP PERFORMANCE
# ==========================================

final_backup = backup[
    backup["stage"] == 2
].copy()

final_backup["storage_mib"] = (
    final_backup["storage_bytes"] / 1024**2
)

storage = final_backup.groupby("strategy").agg(
    trials=("seed", "count"),
    mean_storage_mib=("storage_mib", "mean"),
    std_storage_mib=("storage_mib", "std"),
    mean_backup_seconds=("backup_seconds", "mean")
)

full_size = storage.loc[
    "full", "mean_storage_mib"
]

storage["storage_saving_pct"] = (
    1 - storage["mean_storage_mib"] / full_size
) * 100

storage.round(4).to_csv(
    OUTPUT / "backup_comparison.csv"
)

print("\nBACKUP PERFORMANCE")
print(storage.round(4).to_string())

# ==========================================
# 2. RECOVERY SUCCESS BY SCENARIO
# ==========================================

summary = recovery.groupby(
    ["scenario", "damage_pct", "strategy"]
).agg(
    trials=("seed", "count"),
    errors=("status", lambda x: (x == "ERROR").sum()),
    mean_correct_files=("preincident_correct", "mean"),
    mean_success_pct=("preincident_success_pct", "mean"),
    std_success_pct=("preincident_success_pct", "std"),
    mean_snapshot_success=("snapshot_success_pct", "mean"),
    mean_rpo_seconds=("rpo_seconds", "mean"),
    mean_rto_seconds=("rto_snapshot_seconds", "mean"),
    std_rto_seconds=("rto_snapshot_seconds", "std"),
    mean_cpu_pct=("system_cpu_pct", "mean"),
    mean_ram_mib=("process_peak_rss_mib", "mean")
)

summary.round(4).to_csv(
    OUTPUT / "recovery_comparison.csv"
)

print("\nRECOVERY PERFORMANCE")
print(summary.round(4).to_string())

# ==========================================
# 3. RANSOMWARE SIMULATION
# ==========================================

ransomware = recovery[
    recovery["scenario"] == "ransomware_sim"
]

ransomware_table = ransomware.pivot_table(
    index="strategy",
    columns="damage_pct",
    values="preincident_success_pct",
    aggfunc="mean"
)

ransomware_table.round(4).to_csv(
    OUTPUT / "ransomware_comparison.csv"
)

print("\nRANSOMWARE SIMULATION")
print(ransomware_table.round(4))

# ==========================================
# 4. OBJECT LOCK ABLATION
# ==========================================

object_lock_rows = []

for folder in sorted(
    RESULTS.glob("immutable_*")
):

    path = folder / "immutable_results.csv"

    if not path.exists():
        continue

    if not (folder / "run_info.json").exists():
        continue

    df = pd.read_csv(path)

    if len(df) != 2:
        continue

    df["experiment"] = folder.name

    object_lock_rows.append(df)

if object_lock_rows:

    lock_data = pd.concat(
        object_lock_rows,
        ignore_index=True
    )

    lock_data.to_csv(
        OUTPUT / "object_lock_results.csv",
        index=False
    )

    lock_summary = lock_data.groupby(
        "strategy"
    ).agg(
        trials=("experiment", "count"),
        mean_restore_success=("restore_success_pct", "mean"),
        deletion_denied=(
            "delete_version",
            lambda x: (x == "DENIED").sum()
        ),
        recovery_pass=(
            "recovery_status",
            lambda x: (x == "PASS").sum()
        )
    )

    lock_summary.round(4).to_csv(
        OUTPUT / "object_lock_summary.csv"
    )

    print("\nOBJECT LOCK ABLATION")
    print(lock_summary.to_string())

# ==========================================
# 5. ERROR ANALYSIS
# ==========================================

errors = recovery[
    recovery["status"] == "ERROR"
]

errors.to_csv(
    OUTPUT / "experiment_errors.csv",
    index=False
)

metadata = {
    "experiment": run.name,
    "recovery_trials": len(recovery),
    "backup_trials": len(backup),
    "seeds": sorted(
        recovery["seed"].unique().tolist()
    ),
    "pass": int(
        (recovery["status"] == "PASS").sum()
    ),
    "partial": int(
        (recovery["status"] == "PARTIAL").sum()
    ),
    "errors": len(errors)
}

(OUTPUT / "final_summary.json").write_text(
    json.dumps(metadata, indent=4),
    encoding="utf-8"
)

print("\nFINAL SUMMARY")
print(json.dumps(metadata, indent=4))

print("\nOutput:", OUTPUT)

print("FINAL SUMMARY COMPLETED")
