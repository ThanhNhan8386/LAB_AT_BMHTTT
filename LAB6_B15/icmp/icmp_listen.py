from pathlib import Path
from scapy.all import conf, sniff, IP, ICMP, wrpcap

OUTPUT = Path(__file__).resolve().parent / "icmp_original.pcap"


def find_loopback():
    for card in conf.ifaces.values():
        if "npf_loopback" in card.network_name.lower():
            return card
        if card.name == "lo":
            return card
    return None


def show_packet(packet):
    if IP in packet and ICMP in packet:
        icmp = packet[ICMP]
        print(f"{packet[IP].src} -> {packet[IP].dst} "
              f"Type={icmp.type} ID={icmp.id} Seq={icmp.seq}")


iface = find_loopback()
if iface is None:
    raise SystemExit("Khong tim thay Loopback")

OUTPUT.unlink(missing_ok=True)

print("Waiting for local ping...", flush=True)
packets = sniff(iface=iface, filter="icmp and host 127.0.0.1",
                prn=show_packet, count=6, timeout=30)

requests = [p for p in packets if ICMP in p
            and p[ICMP].type == 8]

if requests:
    wrpcap(str(OUTPUT), requests[0][IP])
    print("Saved:", OUTPUT.name)
else:
    print("No echo request captured")