
from pathlib import Path
from datetime import datetime, timezone
import csv
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import time

# ==========================================
# 1. PROJECT CONFIGURATION
# ==========================================

ROOT = Path(__file__).resolve().parents[1]

RUN = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

OUT = ROOT / "results" / "raw" / ("pilot_" + RUN)
WORK = ROOT / "workspace" / ("pilot_" + RUN)
SOURCE = WORK / "source"

REPOS = ROOT / "backups" / ("pilot_" + RUN)

PASSWORD = ROOT / "config" / "restic-password.local.txt"


# ==========================================
# 2. SUPPORT FUNCTIONS
# ==========================================

def sha(path):
    h = hashlib.sha256()

    with path.open("rb") as f:
        for chunk in iter(
            lambda: f.read(1024 * 1024), b""
        ):
            h.update(chunk)

    return h.hexdigest()


def manifest(folder):
    return {
        p.relative_to(folder).as_posix(): sha(p)
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


def size(folder):
    return sum(
        p.stat().st_size
        for p in folder.rglob("*")
        if p.is_file()
    )


def utc():
    return datetime.now(timezone.utc).isoformat()


def save_csv(path, rows):

    with path.open(
        "w", newline="", encoding="utf-8"
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=list(rows[0])
        )

        writer.writeheader()
        writer.writerows(rows)


# ==========================================
# 3. RESTIC COMMAND EXECUTION
# ==========================================

def run_restic(repo, label, *args):

    cmd = [
        "restic",
        "-r",
        str(repo),
        *map(str, args)
    ]

    start = time.perf_counter()

    result = subprocess.run(
        cmd,
        cwd=WORK,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace"
    )

    elapsed = time.perf_counter() - start

    (OUT / (label + ".log")).write_text(
        result.stdout + "\n" + result.stderr,
        encoding="utf-8"
    )

    if result.returncode:
        raise RuntimeError(
            f"Restic failed: {label}, "
            f"exit={result.returncode}; see {OUT}"
        )

    return result.stdout, elapsed


# ==========================================
# 4. BACKUP FUNCTION
# ==========================================

def backup(repo, strategy, stage):

    if stage == 0 or strategy == "full":

        repo.mkdir(parents=True)

        run_restic(
            repo,
            f"{strategy}_t{stage}_init",
            "init"
        )

    start = utc()

    raw, elapsed = run_restic(
        repo,
        f"{strategy}_t{stage}_backup",
        "--json",
        "backup",
        "source"
    )

    summary = next(
        x for x in (
            json.loads(line)
            for line in raw.splitlines()
            if line.strip()
        )
        if x.get("message_type") == "summary"
    )

    snapshot = summary["snapshot_id"]

    total = size(REPOS / strategy)

    rows.append({
        "strategy": strategy,
        "stage": stage,
        "snapshot_id": snapshot,
        "backup_started_utc": start,
        "backup_finished_utc": utc(),
        "backup_seconds": round(elapsed, 6),
        "repository_bytes": total
    })

    print(
        f"{strategy.upper()} T{stage}: "
        f"{snapshot} | "
        f"{elapsed:.2f}s | "
        f"{total / 1024**2:.2f} MiB",
        flush=True
    )

    save_csv(
        OUT / "backup_results.csv",
        rows
    )

    return snapshot


# ==========================================
# 5. VALIDATE ENVIRONMENT
# ==========================================

if not shutil.which("restic"):
    raise SystemExit("Restic not found on PATH")

clean = ROOT / "dataset" / "clean"

synthetic = sorted(
    (ROOT / "dataset" / "synthetic").glob("*.bin")
)

if (
    not clean.is_dir()
    or not any(
        p.is_file() for p in clean.rglob("*")
    )
    or len(synthetic) < 50
):
    raise SystemExit(
        "Prepare clean dataset and "
        "at least 50 synthetic files first"
    )


# ==========================================
# 6. RESTIC PASSWORD
# ==========================================

PASSWORD.parent.mkdir(
    parents=True,
    exist_ok=True
)

if not PASSWORD.exists():

    PASSWORD.write_text(
        secrets.token_hex(32) + "\n",
        encoding="ascii"
    )

env = os.environ.copy()

for key in (
    "RESTIC_PASSWORD",
    "RESTIC_PASSWORD_COMMAND",
    "RESTIC_REPOSITORY",
    "RESTIC_REPOSITORY_FILE"
):
    env.pop(key, None)

env["RESTIC_PASSWORD_FILE"] = str(PASSWORD)


# ==========================================
# 7. PREPARE EXPERIMENT WORKSPACE
# ==========================================

OUT.mkdir(parents=True)
WORK.mkdir(parents=True)

shutil.copytree(clean, SOURCE)

rows = []
snapshots = {}

inc = REPOS / "incremental" / "repo"


# ==========================================
# 8. EXECUTE T0, T1, T2 BACKUP
# ==========================================

for stage in range(3):

    if stage:

        target = SOURCE / "synthetic"

        target.mkdir(exist_ok=True)

        for p in synthetic[
            (stage - 1) * 20:stage * 20
        ]:

            shutil.copy2(
                p,
                target / p.name
            )

    expected = manifest(SOURCE)

    (OUT / f"manifest_t{stage}.json").write_text(
        json.dumps(expected, indent=2),
        encoding="utf-8"
    )

    full = REPOS / "full" / f"t{stage}"

    snapshots["full"] = (
        full,
        backup(full, "full", stage)
    )

    snapshots["incremental"] = (
        inc,
        backup(inc, "incremental", stage)
    )


# ==========================================
# 9. T3 - GENERATE UNBACKED DATA
# ==========================================

for p in synthetic[40:50]:

    shutil.copy2(
        p,
        SOURCE / "synthetic" / p.name
    )

preincident = manifest(SOURCE)

(OUT / "manifest_preincident.json").write_text(
    json.dumps(preincident, indent=2),
    encoding="utf-8"
)


# ==========================================
# 10. RESTORE AND SHA256 VERIFICATION
# ==========================================

results = []

for strategy, (repo, snapshot) in snapshots.items():

    run_restic(
        repo,
        f"{strategy}_check",
        "check"
    )

    destination = WORK / ("restored_" + strategy)

    start = time.perf_counter()

    _, restore_time = run_restic(
        repo,
        f"{strategy}_restore",
        "restore",
        snapshot,
        "--target",
        destination
    )

    restored = manifest(destination / "source")

    correct = sum(
        restored.get(k) == v
        for k, v in expected.items()
    )

    pre_correct = sum(
        restored.get(k) == v
        for k, v in preincident.items()
    )

    extra = len(
        restored.keys() - expected.keys()
    )

    results.append({

        "strategy": strategy,

        "snapshot_id": snapshot,

        "expected_files": len(expected),

        "restored_files": len(restored),

        "correct_files": correct,

        "unexpected_files": extra,

        "snapshot_success_pct": round(
            100 * correct / len(expected), 4
        ),

        "preincident_files": len(preincident),

        "preincident_success_pct": round(
            100 * pre_correct / len(preincident), 4
        ),

        "missing_preincident_files":
            len(preincident) - pre_correct,

        "restore_seconds": round(
            restore_time, 6
        ),

        "restore_verify_seconds": round(
            time.perf_counter() - start, 6
        ),

        "status": (
            "PASS"
            if correct == len(expected) and extra == 0
            else "FAIL"
        )
    })

    print(results[-1], flush=True)

    save_csv(
        OUT / "restore_results.csv",
        results
    )


# ==========================================
# 11. SAVE EXPERIMENT INFORMATION
# ==========================================

(OUT / "run_info.json").write_text(

    json.dumps({

        "run_id": RUN,

        "workspace": str(WORK),

        "repositories": str(REPOS),

        "incremental_repo": str(inc),

        "incremental_snapshot":
            snapshots["incremental"][1],

        "note": (
            "Pilot only; no incident timing "
            "or ransomware scenario measured."
        )

    }, indent=2),

    encoding="utf-8"
)

print("PILOT COMPLETED:", OUT)

if any(
    r["status"] != "PASS"
    for r in results
):
    raise SystemExit(2)
