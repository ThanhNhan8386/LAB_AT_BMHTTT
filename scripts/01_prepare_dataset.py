
from pathlib import Path
import hashlib
import shutil
import csv
import json
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "dataset/extracted"
OUTPUT = ROOT / "dataset/clean"
MANIFEST = ROOT / "dataset/manifest"
RESULTS = ROOT / "results"

ALLOWED = {".pdf", ".docx", ".xlsx", ".jpg", ".csv"}

OUTPUT.mkdir(parents=True, exist_ok=True)
MANIFEST.mkdir(parents=True, exist_ok=True)
RESULTS.mkdir(parents=True, exist_ok=True)


def calculate_sha256(path):
    sha256 = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


if not SOURCE.is_dir():
    raise SystemExit("ERROR: dataset/extracted not found")

seen = set()
records = []
counts = Counter()
total_scanned = 0
duplicates = 0
empty_files = 0
unsupported = 0

print("=" * 60)
print("NAPIERONE DATASET PREPROCESSING")
print("=" * 60)

for file in sorted(SOURCE.rglob("*")):

    if not file.is_file() or file.is_symlink():
        continue

    total_scanned += 1
    extension = file.suffix.lower()

    if extension not in ALLOWED:
        unsupported += 1
        continue

    if file.stat().st_size == 0:
        empty_files += 1
        continue

    sha256 = calculate_sha256(file)

    if sha256 in seen:
        duplicates += 1
        continue

    seen.add(sha256)

    target_folder = OUTPUT / extension[1:]
    target_folder.mkdir(exist_ok=True)

    target = target_folder / f"{sha256}{extension}"

    shutil.copy2(file, target)

    records.append({
        "path": target.relative_to(OUTPUT).as_posix(),
        "original_path": file.relative_to(SOURCE).as_posix(),
        "extension": extension,
        "size_bytes": target.stat().st_size,
        "sha256": sha256
    })

    counts[extension] += 1

if not records:
    raise SystemExit("ERROR: No valid dataset files found")

expected = {r["path"] for r in records}
existing = {
    p.relative_to(OUTPUT).as_posix()
    for p in OUTPUT.rglob("*")
    if p.is_file()
}

if existing - expected:
    raise SystemExit(
        "ERROR: Unexpected old files in dataset/clean. "
        "Move them outside clean before continuing."
    )

with (MANIFEST / "files.csv").open(
    "w", newline="", encoding="utf-8"
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=[
            "path",
            "original_path",
            "extension",
            "size_bytes",
            "sha256"
        ]
    )

    writer.writeheader()
    writer.writerows(records)

total_size = sum(r["size_bytes"] for r in records)

summary = {
    "total_scanned": total_scanned,
    "valid_files": len(records),
    "duplicate_files": duplicates,
    "empty_files": empty_files,
    "unsupported_files": unsupported,
    "total_bytes": total_size,
    "total_mib": round(total_size / 1024**2, 2),
    "file_types": dict(counts)
}

with (RESULTS / "preprocessing_summary.json").open(
    "w", encoding="utf-8"
) as file:
    json.dump(summary, file, indent=4)

print("Total scanned      :", total_scanned)
print("Valid files        :", len(records))
print("Duplicate files    :", duplicates)
print("Empty files        :", empty_files)
print("Unsupported files  :", unsupported)
print("Dataset size (MiB) :", summary["total_mib"])

print("\nFILE DISTRIBUTION")

for extension, count in sorted(counts.items()):
    print(extension, ":", count)

print("\nManifest saved: dataset/manifest/files.csv")
print("PREPROCESSING COMPLETED")
print("=" * 60)
