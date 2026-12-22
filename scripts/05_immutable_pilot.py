
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import base64
import shutil
import subprocess
import os
import time
import json
import csv
import zipfile

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

# ==========================================
# 1. CONFIGURATION
# ==========================================

ROOT = Path(__file__).resolve().parents[1]

RUN = datetime.now(timezone.utc).strftime(
    "%Y%m%d-%H%M%S-%f"
)

RESULTS = ROOT / "results/raw"

OUT = RESULTS / ("immutable_" + RUN)

WORK = ROOT / "workspace" / ("immutable_" + RUN)

PASSWORD = ROOT / "config/restic-password.local.txt"

ENDPOINT = "http://127.0.0.1:9000"

BUCKETS = {
    "mutable": f"rrlab-mutable-{RUN}",
    "immutable": f"rrlab-immutable-{RUN}"
}

KEY = "pilot-test-copy.zip"


# ==========================================
# 2. SUPPORT FUNCTIONS
# ==========================================

def digest(path, algorithm="sha256"):

    h = hashlib.new(algorithm)

    with path.open("rb") as f:

        for chunk in iter(
            lambda: f.read(1024 * 1024), b""
        ):
            h.update(chunk)

    return h


def manifest(folder):

    return {
        p.relative_to(folder).as_posix():
        digest(p).hexdigest()

        for p in sorted(folder.rglob("*"))

        if p.is_file()
    }


def read_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def save_json(path, data):

    path.write_text(
        json.dumps(data, indent=2, default=str),
        encoding="utf-8"
    )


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


def download(s3, bucket, version, path):

    start = time.perf_counter()

    body = s3.get_object(
        Bucket=bucket,
        Key=KEY,
        VersionId=version
    )["Body"]

    try:

        with path.open("wb") as f:

            shutil.copyfileobj(
                body, f,
                length=1024 * 1024
            )

    finally:

        body.close()

    return time.perf_counter() - start


# ==========================================
# 3. MAIN PROGRAM
# ==========================================

def main():

    # ======================================
    # FIND COMPLETED BACKUP PILOT
    # ======================================

    pilots = sorted(
        p for p in RESULTS.glob("pilot_*")

        if (p / "run_info.json").is_file()

        and (p / "restore_results.csv").is_file()
    )

    if not pilots:

        raise SystemExit(
            "Run 04_backup_pilot.py first"
        )

    pilot = pilots[-1]

    with (
        pilot / "restore_results.csv"
    ).open(
        encoding="utf-8",
        newline=""
    ) as f:

        previous = list(csv.DictReader(f))

    if (
        len(previous) != 2

        or any(
            r["status"] != "PASS"
            for r in previous
        )
    ):

        raise SystemExit(
            "Local backup pilot must PASS first"
        )

    info = read_json(
        pilot / "run_info.json"
    )

    repo = Path(
        info["incremental_repo"]
    ).resolve()

    snapshot = info["incremental_snapshot"]

    expected = read_json(
        pilot / "manifest_t2.json"
    )

    preincident = read_json(
        pilot / "manifest_preincident.json"
    )

    if (
        not repo.is_relative_to(
            (ROOT / "backups").resolve()
        )

        or not (repo / "config").is_file()
    ):

        raise SystemExit(
            "Invalid local lab repository"
        )

    if (
        not PASSWORD.is_file()

        or not expected

        or not preincident
    ):

        raise SystemExit(
            "Missing password or manifest"
        )

    if not shutil.which("restic"):

        raise SystemExit(
            "Restic not found on PATH"
        )

    if (
        not os.getenv("MINIO_ROOT_USER")

        or not os.getenv("MINIO_ROOT_PASSWORD")
    ):

        raise SystemExit(
            "Set MINIO_ROOT_USER and "
            "MINIO_ROOT_PASSWORD first"
        )

    OUT.mkdir(parents=True)
    WORK.mkdir(parents=True)

    print("=" * 65)
    print("IMMUTABLE BACKUP EXPERIMENT")
    print("=" * 65)

    print("Source pilot:", pilot.name)
    print("Snapshot:", snapshot)
    print("Expected files:", len(expected))


    # ======================================
    # 4. CONNECT TO MINIO
    # ======================================

    s3 = boto3.client(

        "s3",

        endpoint_url=ENDPOINT,

        aws_access_key_id=os.environ[
            "MINIO_ROOT_USER"
        ],

        aws_secret_access_key=os.environ[
            "MINIO_ROOT_PASSWORD"
        ],

        region_name="us-east-1",

        config=Config(

            signature_version="s3v4",

            s3={
                "addressing_style": "path"
            },

            request_checksum_calculation=(
                "when_required"
            ),

            response_checksum_validation=(
                "when_required"
            )
        )
    )

    s3.list_buckets()

    print("MinIO connection: SUCCESS")


    # ======================================
    # 5. CREATE NEW LAB BUCKETS
    # ======================================

    mutable = BUCKETS["mutable"]
    immutable = BUCKETS["immutable"]

    existing = {
        b["Name"]
        for b in s3.list_buckets()["Buckets"]
    }

    if existing.intersection(BUCKETS.values()):

        raise RuntimeError(
            "Bucket name collision; "
            "rerun the script"
        )

    # Mutable bucket

    s3.create_bucket(
        Bucket=mutable
    )

    s3.put_bucket_versioning(

        Bucket=mutable,

        VersioningConfiguration={
            "Status": "Enabled"
        }
    )

    # Immutable bucket

    s3.create_bucket(

        Bucket=immutable,

        ObjectLockEnabledForBucket=True
    )

    s3.put_object_lock_configuration(

        Bucket=immutable,

        ObjectLockConfiguration={

            "ObjectLockEnabled": "Enabled",

            "Rule": {

                "DefaultRetention": {

                    "Mode": "COMPLIANCE",

                    "Days": 1
                }
            }
        }
    )

    bucket_config = {

        "mutable_bucket": mutable,

        "immutable_bucket": immutable,

        "mutable_versioning":
            s3.get_bucket_versioning(
                Bucket=mutable
            ),

        "immutable_versioning":
            s3.get_bucket_versioning(
                Bucket=immutable
            ),

        "object_lock":
            s3.get_object_lock_configuration(
                Bucket=immutable
            )
    }

    save_json(
        OUT / "bucket_config.json",
        bucket_config
    )

    print("Mutable bucket:", mutable)

    print("Immutable bucket:", immutable)

    print("Object Lock: COMPLIANCE - 1 DAY")


    # ======================================
    # 6. PACKAGE RESTIC REPOSITORY
    # ======================================

    print("\nCreating repository archive...")

    archive = WORK / "repository.zip"

    start = time.perf_counter()

    with zipfile.ZipFile(

        archive,

        "w",

        compression=zipfile.ZIP_STORED

    ) as z:

        for p in sorted(repo.rglob("*")):

            if p.is_file():

                z.write(
                    p,
                    p.relative_to(repo).as_posix()
                )

    pack_seconds = time.perf_counter() - start

    archive_sha = digest(
        archive
    ).hexdigest()

    archive_md5 = base64.b64encode(
        digest(archive, "md5").digest()
    ).decode("ascii")

    archive_bytes = archive.stat().st_size

    print(
        "Archive size MiB:",
        round(archive_bytes / 1024**2, 2)
    )

    print(
        "Archive SHA256:",
        archive_sha
    )


    # ======================================
    # 7. UPLOAD AND VERIFY BACKUP
    # ======================================

    uploads = []

    for strategy, bucket in BUCKETS.items():

        start = time.perf_counter()

        with archive.open("rb") as f:

            response = s3.put_object(

                Bucket=bucket,

                Key=KEY,

                Body=f,

                ContentLength=archive_bytes,

                ContentMD5=archive_md5
            )

        elapsed = time.perf_counter() - start

        version = response.get("VersionId")

        if not version or version == "null":

            raise RuntimeError(
                "Versioning not enabled"
            )

        before = WORK / (
            f"{strategy}_before.zip"
        )

        download(
            s3,
            bucket,
            version,
            before
        )

        if digest(before).hexdigest() != archive_sha:

            raise RuntimeError(
                "Upload SHA256 mismatch"
            )

        mode = ""
        until = ""

        if strategy == "immutable":

            retention = s3.get_object_retention(

                Bucket=bucket,

                Key=KEY,

                VersionId=version

            )["Retention"]

            mode = retention["Mode"]

            until = retention["RetainUntilDate"]

            if (

                mode != "COMPLIANCE"

                or until <= datetime.now(timezone.utc)
            ):

                raise RuntimeError(
                    "Retention not active"
                )

            save_json(
                OUT / "retention.json",
                retention
            )

        uploads.append({

            "strategy": strategy,

            "bucket": bucket,

            "version_id": version,

            "archive_bytes": archive_bytes,

            "upload_seconds": round(elapsed, 6),

            "archive_sha256": archive_sha,

            "retention_mode": mode,

            "retain_until": str(until),

            "integrity": "PASS"
        })

        save_csv(
            OUT / "upload_results.csv",
            uploads
        )

        print(
            strategy.upper(),
            "UPLOAD: PASS",
            flush=True
        )


    # ======================================
    # 8. PREPARE RESTIC ENVIRONMENT
    # ======================================

    env = os.environ.copy()

    for k in (

        "RESTIC_PASSWORD",

        "RESTIC_PASSWORD_COMMAND",

        "RESTIC_REPOSITORY",

        "RESTIC_REPOSITORY_FILE"
    ):

        env.pop(k, None)

    env["RESTIC_PASSWORD_FILE"] = str(
        PASSWORD
    )

    rows = []


    # ======================================
    # 9. CONTROLLED OBJECT LOCK TEST
    # ======================================
    # Only newly created lab copies are tested.
    # Original data and repositories are preserved.

    for upload in uploads:

        strategy = upload["strategy"]

        bucket = upload["bucket"]

        version = upload["version_id"]

        fault_start = time.perf_counter()

        error_code = ""

        error_message = ""

        try:

            s3.delete_object(

                Bucket=bucket,

                Key=KEY,

                VersionId=version
            )

            delete_status = "ALLOWED"

        except ClientError as e:

            error_code = e.response[
                "Error"
            ]["Code"]

            error_message = e.response[
                "Error"
            ].get("Message", "")

            # FIX: Handle MinIO WORM protection

            if (

                error_code == "AccessDenied"

                or (

                    error_code == "InvalidRequest"

                    and "WORM" in error_message.upper()
                )
            ):

                delete_status = "DENIED"

                print(
                    "Protection:",
                    error_message
                )

            else:

                raise

        test_seconds = (
            time.perf_counter() - fault_start
        )

        downloaded = WORK / (
            f"{strategy}_download.zip"
        )

        available = True

        archive_match = False

        correct = 0

        pre_correct = 0

        extra = 0

        download_seconds = None

        restore_seconds = None

        recovery_seconds = None

        recovery = "NOT_AVAILABLE"

        start = time.perf_counter()

        try:

            download_seconds = download(

                s3,

                bucket,

                version,

                downloaded
            )

        except ClientError as e:

            if e.response["Error"]["Code"] in (

                "404",

                "NoSuchKey",

                "NoSuchVersion",

                "NotFound"
            ):

                available = False

            else:

                raise

        print(

            strategy.upper(),

            "DELETE:", delete_status,

            "| AVAILABLE:", available
        )


        # ==================================
        # 10. RESTORE FROM MINIO
        # ==================================

        if available:

            archive_match = (
                digest(downloaded).hexdigest()
                == archive_sha
            )

            if archive_match:

                recovered_repo = WORK / (
                    f"{strategy}_repository"
                )

                recovered_repo.mkdir()

                with zipfile.ZipFile(
                    downloaded
                ) as z:

                    for member in z.infolist():

                        target = (
                            recovered_repo
                            / member.filename
                        ).resolve()

                        if not target.is_relative_to(
                            recovered_repo.resolve()
                        ):

                            raise RuntimeError(
                                "Invalid archive path"
                            )

                    z.extractall(
                        recovered_repo
                    )

                destination = WORK / (
                    f"{strategy}_restored"
                )

                t = time.perf_counter()

                proc = subprocess.run(

                    [
                        "restic",

                        "-r",

                        str(recovered_repo),

                        "restore",

                        snapshot,

                        "--target",

                        str(destination)
                    ],

                    env=env,

                    capture_output=True,

                    text=True,

                    encoding="utf-8",

                    errors="replace"
                )

                restore_seconds = (
                    time.perf_counter() - t
                )

                (
                    OUT / f"{strategy}_restore.log"
                ).write_text(

                    proc.stdout + "\n" + proc.stderr,

                    encoding="utf-8"
                )


                # ==========================
                # 11. SHA256 VERIFICATION
                # ==========================

                if proc.returncode == 0:

                    actual = manifest(
                        destination / "source"
                    )

                    correct = sum(

                        actual.get(k) == v

                        for k, v in expected.items()
                    )

                    pre_correct = sum(

                        actual.get(k) == v

                        for k, v in preincident.items()
                    )

                    extra = len(

                        actual.keys()

                        - expected.keys()
                    )

                    recovery = (

                        "PASS"

                        if (
                            correct == len(expected)

                            and extra == 0
                        )

                        else "VERIFY_FAIL"
                    )

                    recovery_seconds = (
                        time.perf_counter() - start
                    )

                else:

                    recovery = "RESTIC_ERROR"

            else:

                recovery = "ARCHIVE_HASH_FAIL"


        # ==================================
        # 12. SAVE EXPERIMENT RESULTS
        # ==================================

        row = {

            "strategy": strategy,

            "bucket": bucket,

            "delete_version": delete_status,

            "error_code": error_code,

            "error_message": error_message,

            "archive_available": available,

            "archive_sha256_match": archive_match,

            "expected_files": len(expected),

            "correct_files": correct,

            "unexpected_files": extra,

            "restore_success_pct": round(

                100 * correct / len(expected),

                4
            ),

            "preincident_files": len(preincident),

            "preincident_success_pct": round(

                100 * pre_correct / len(preincident),

                4
            ),

            "test_seconds": round(test_seconds, 6),

            "download_seconds": download_seconds,

            "restore_seconds": restore_seconds,

            "recovery_seconds": recovery_seconds,

            "recovery_status": recovery
        }

        rows.append(row)

        save_csv(

            OUT / "immutable_results.csv",

            rows
        )

        print(

            strategy.upper(),

            "RESTORE:", recovery,

            "| SHA256:", correct,

            "/", len(expected)
        )


    # ======================================
    # 13. SAVE EXPERIMENT METADATA
    # ======================================

    save_json(

        OUT / "run_info.json",

        {

            "run_id": RUN,

            "source_pilot": str(pilot),

            "snapshot": snapshot,

            "archive_bytes": archive_bytes,

            "archive_sha256": archive_sha,

            "pack_seconds": pack_seconds,

            "retention_days": 1,

            "retention_mode": "COMPLIANCE",

            "buckets": BUCKETS,

            "note": (

                "Single local storage pilot. "

                "Recovery time includes download, "

                "extraction, restore and verification."
            )
        }
    )


    # ======================================
    # 14. FINAL RESULT
    # ======================================

    print("\n" + "=" * 65)

    print("EXPERIMENT RESULTS")

    print("=" * 65)

    for row in rows:

        print(

            row["strategy"].upper(),

            "| DELETE:", row["delete_version"],

            "| RECOVERY:", row["recovery_status"],

            "| SUCCESS:", row["restore_success_pct"]
        )

    print("\nResults:", OUT)

    passed = (

        rows[0]["delete_version"] == "ALLOWED"

        and not rows[0]["archive_available"]

        and rows[1]["delete_version"] == "DENIED"

        and rows[1]["recovery_status"] == "PASS"
    )

    if not passed:

        raise SystemExit(
            "PILOT EXPECTATIONS NOT MET; "
            "check CSV and logs"
        )

    print("\nMINIO PILOT COMPLETED")

    print("=" * 65)


if __name__ == "__main__":

    main()
