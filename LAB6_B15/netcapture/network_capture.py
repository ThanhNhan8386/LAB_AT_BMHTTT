from scapy.all import conf, sniff, IP, TCP
from os import getenv

PORT = int(getenv("LAB6_PORT", "8080"))


def find_loopback():
    for card in conf.ifaces.values():
        if "npf_loopback" in card.network_name.lower():
            return card
        if card.name == "lo":
            return card
    return None


def show_packet(packet):
    if IP in packet and TCP in packet:
        ip = packet[IP]
        tcp = packet[TCP]
        print(f"{ip.src}:{tcp.sport} -> {ip.dst}:{tcp.dport} "
              f"Flags={tcp.flags} Len={len(packet)}")


iface = find_loopback()
if iface is None:
    raise SystemExit("Khong tim thay card Loopback.")

print(f"Listening for local TCP {PORT} (30 seconds)...")
sniff(iface=iface, filter=f"tcp port {PORT}",
      prn=show_packet, store=False, count=20, timeout=30)