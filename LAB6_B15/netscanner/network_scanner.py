from scapy.all import ARP, Ether, srp, conf
from scapy.interfaces import resolve_iface
import requests


def get_vendor(mac):
    try:
        response = requests.get(
            f"https://api.macvendors.com/{mac}",
            timeout=5
        )
        if response.status_code == 200:
            return response.text
    except requests.RequestException:
        pass
    return "Unknown"


iface, my_ip, gateway = conf.route.route("0.0.0.0")
card = resolve_iface(iface)

print("Card mang:", card.name)
print("IP may nay:", my_ip)
print("Gateway:", gateway)

if gateway == "0.0.0.0":
    raise SystemExit("Khong tim thay Gateway")

confirm = input("Xac nhan dung mang rieng (y/N): ")
if confirm.lower() != "y":
    raise SystemExit("Da huy.")

packet = Ether(dst="ff:ff:ff:ff:ff:ff") / ARP(pdst=gateway)
answered, _ = srp(packet, iface=card, timeout=3, verbose=False)

if not answered:
    print("No ARP reply")
else:
    for sent, received in answered:
        print("IP:", received.psrc, "| MAC:", received.hwsrc)
        choice = input("Tra hang MAC? (y/N): ")
        if choice.lower() == "y":
            print("Vendor:", get_vendor(received.hwsrc))