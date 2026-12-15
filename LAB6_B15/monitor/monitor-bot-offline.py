import psutil
import time

for sample in range(1, 4):
    cpu = psutil.cpu_percent(interval=1)
    ram = psutil.virtual_memory().percent
    text = (
        f"Lab 6 | Sample {sample}\nCPU: {cpu}%\nRAM: {ram}%"
    )
    print("Local:", text)
    if sample < 3:
        time.sleep(60)