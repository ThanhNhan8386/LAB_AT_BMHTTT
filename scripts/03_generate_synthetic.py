
from pathlib import Path
import random
import hashlib
import csv

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dataset/synthetic"
MANIFEST = ROOT / "dataset/manifest"

SEED = 42
TOTAL_FILES = 100

rng = random.Random(SEED)

OUTPUT.mkdir(parents=True, exist_ok=True)
MANIFEST.mkdir(parents=True, exist_ok=True)

records = []

print("=" * 60)
print("SYNTHETIC DATA GENERATION")
print("=" * 60)

for i in range(TOTAL_FILES):

    size_kib = rng.randint(10, 500)

    file = OUTPUT / f"synthetic_{i + 1:03d}.bin"

    content = rng.randbytes(size_kib * 1024)

    file.write_bytes(content)

    sha256 = hashlib.sha256(content).hexdigest()

    records.append({
        "filename": file.name,
        "size_bytes": len(content),
        "sha256": sha256,
        "seed": SEED
    })

with (MANIFEST / "synthetic_manifest.csv").open(
    "w", newline="", encoding="utf-8"
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=[
            "filename",
            "size_bytes",
            "sha256",
            "seed"
        ]
    )

    writer.writeheader()
    writer.writerows(records)

total_bytes = sum(r["size_bytes"] for r in records)

print("Random seed:", SEED)
print("Generated files:", len(records))
print("Total size (MiB):", round(total_bytes / 1024**2, 2))
print("Output: dataset/synthetic")
print("Manifest: dataset/manifest/synthetic_manifest.csv")

print("\nSYNTHETIC DATA GENERATION COMPLETED")
print("=" * 60)
