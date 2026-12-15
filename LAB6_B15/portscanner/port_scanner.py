import socket
import errno
from os import getenv

PORT = int(getenv("LAB6_PORT", "8080"))
HOST = "127.0.0.1"

for port in [80, 443, PORT]:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(3)
        result = sock.connect_ex((HOST, port))
        if result == 0:
            print(f"Port {port}: OPEN")
        else:
            print(f"Port {port}: CLOSED (refused)" if result in (errno.ECONNREFUSED, 10061) else f"Port {port}: UNKNOWN ({result})")