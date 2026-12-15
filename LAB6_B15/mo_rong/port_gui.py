import socket
import errno
import tkinter as tk
from os import getenv

PORT = int(getenv("LAB6_PORT", "8080"))


def scan():
    result.delete("1.0", tk.END)
    for port in [80, 443, PORT]:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(3)
            code = sock.connect_ex(("127.0.0.1", port))
            if code == 0:
                status = "OPEN"
            elif code in (errno.ECONNREFUSED, 10061):
                status = "CLOSED (refused)"
            else:
                status = f"UNKNOWN ({code})"
            result.insert(tk.END, f"Port {port}: {status}\n")


root = tk.Tk()
root.title("Lab 6 - Port Scanner")
tk.Button(root, text="Quet", command=scan).pack(pady=10)
result = tk.Text(root, width=45, height=8)
result.pack(padx=10, pady=10)
root.mainloop()