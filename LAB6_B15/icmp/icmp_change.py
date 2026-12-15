from pathlib import Path
from scapy.all import IP, ICMP, Raw, rdpcap, wrpcap

BASE = Path(__file__).resolve().parent
ORIGINAL = BASE / "icmp_original.pcap"
OUTPUT = BASE / "icmp_modified.pcap"

if ORIGINAL.exists():
    packets = rdpcap(str(ORIGINAL))
    original = next(
        (p[IP] for p in packets if IP in p and ICMP in p
         and p[ICMP].type == 8
         and p[IP].src == "127.0.0.1"
         and p[IP].dst == "127.0.0.1"), None)
else:
    original = None

if original is None:
    original = IP(src="127.0.0.1", dst="127.0.0.1") / ICMP() / Raw(b"LAB6")
    original = IP(bytes(original))
    print("Source: Offline practice")
else:
    print("Source: Captured ping")

print("Original payload:", bytes(original[ICMP].payload))
print("Original length:", original.len)
print("Original checksum:", original[ICMP].chksum)

modified = original.copy()
modified[ICMP].remove_payload()
modified[ICMP].add_payload(Raw(b"LAB6_MODIFIED"))
del modified[IP].len
del modified[IP].chksum
del modified[ICMP].chksum
modified = IP(bytes(modified))

print("Modified payload:", bytes(modified[ICMP].payload))
modified.show()
wrpcap(str(OUTPUT), modified)
print("Saved:", OUTPUT.name)