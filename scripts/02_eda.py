
from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]

MANIFEST = ROOT / "dataset/manifest/files.csv"
RESULTS = ROOT / "results"
CHARTS = RESULTS / "charts"

CHARTS.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(MANIFEST)

df["size_mib"] = df["size_bytes"] / 1024**2
df["size_kib"] = df["size_bytes"] / 1024

sns.set_theme(style="whitegrid")

summary = df.groupby("extension").agg(
    total_files=("path", "count"),
    total_bytes=("size_bytes", "sum"),
    total_mib=("size_mib", "sum"),
    average_kib=("size_kib", "mean"),
    median_kib=("size_kib", "median"),
    min_kib=("size_kib", "min"),
    max_kib=("size_kib", "max"),
    std_kib=("size_kib", "std")
)

summary.round(3).to_csv(RESULTS / "eda_summary.csv")

print("=" * 70)
print("EXPLORATORY DATA ANALYSIS - NAPIERONE")
print("=" * 70)

print("Total files:", len(df))
print("Total size (MiB):", round(df["size_mib"].sum(), 2))
print("Duplicate hashes:", df["sha256"].duplicated().sum())
print("Missing values:", df.isnull().sum().sum())

print("\nSTATISTICS BY FILE TYPE")
print(summary.round(2).to_string())

# CHART 1: File distribution

plt.figure(figsize=(10, 6))

ax = sns.countplot(
    data=df,
    x="extension",
    hue="extension",
    legend=False
)

for container in ax.containers:
    ax.bar_label(container)

plt.title("File Distribution by Type")
plt.xlabel("File Type")
plt.ylabel("Number of Files")
plt.tight_layout()
plt.savefig(CHARTS / "01_file_distribution.png", dpi=300)
plt.close()

# CHART 2: Storage distribution

storage = df.groupby("extension")["size_mib"].sum()

plt.figure(figsize=(10, 6))

storage.plot(
    kind="pie",
    autopct="%1.1f%%",
    startangle=90
)

plt.title("Storage Distribution by File Type")
plt.ylabel("")
plt.tight_layout()
plt.savefig(CHARTS / "02_storage_distribution.png", dpi=300)
plt.close()

# CHART 3: File size distribution

plt.figure(figsize=(10, 6))

sns.histplot(
    data=df,
    x="size_kib",
    bins=30,
    log_scale=True,
    color="steelblue"
)

plt.title("File Size Distribution")
plt.xlabel("File Size (KiB, logarithmic scale)")
plt.ylabel("Number of Files")
plt.tight_layout()
plt.savefig(CHARTS / "03_file_size_distribution.png", dpi=300)
plt.close()

# CHART 4: File size boxplot

plt.figure(figsize=(10, 6))

sns.boxplot(
    data=df,
    x="extension",
    y="size_kib",
    hue="extension",
    legend=False
)

plt.yscale("log")
plt.title("File Size Variation by Type")
plt.xlabel("File Type")
plt.ylabel("File Size (KiB, logarithmic scale)")
plt.tight_layout()
plt.savefig(CHARTS / "04_file_size_boxplot.png", dpi=300)
plt.close()

print("\nGenerated charts:")

for file in sorted(CHARTS.glob("*.png")):
    print("-", file.name)

print("\nEDA COMPLETED")
print("=" * 70)
