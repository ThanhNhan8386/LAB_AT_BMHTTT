import psutil
import time
import logging
from pathlib import Path

LOG = Path(__file__).resolve().parent / "system_monitor.log"

logging.basicConfig(
    filename=LOG,
    filemode="w",
    level=logging.INFO,
    format="%(asctime)s | %(message)s",
    encoding="utf-8"
)


def report(text):
    print(text)
    logging.info(text)


for sample in range(1, 4):
    cpu = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory()
    disk = psutil.disk_usage(Path.home().anchor)
    network = psutil.net_io_counters()

    report(f"Sample {sample}")
    report(f"CPU: {cpu}%")
    report(f"Memory: {memory.percent}%")
    report(f"Disk: {disk.percent}%")
    report(f"Network sent: {network.bytes_sent} bytes")
    report(f"Network recv: {network.bytes_recv} bytes")

    report("Processes:")
    for process in list(psutil.process_iter(["pid", "name"]))[:5]:
        report(f"PID: {process.info['pid']} | Name: {process.info['name']}")

    report("-" * 40)

    if sample < 3:
        time.sleep(10)

print("Saved:", LOG.name)