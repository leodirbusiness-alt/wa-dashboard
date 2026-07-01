"""
serve.py — Serve the dashboard on your local network.
Access from your phone: http://<YOUR_IP>:8080

Usage:
  python serve.py          # Serve on port 8080
  python serve.py 3000     # Serve on port 3000
"""
import http.server
import socketserver
import socket
import sys
import os
from pathlib import Path

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
DIR = Path(__file__).parent


def get_local_ip():
    """Get the local network IP address."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIR), **kwargs)

    def log_message(self, format, *args):
        # Only log requests for data files
        path = args[0].split(" ")[1] if args else ""
        if "data" in path or ".html" in path:
            print("  " + path)


ip = get_local_ip()

print("")
print("  WA Dashboard Server")
print("  ===================")
print("")
print("  Open on your phone:")
print("  http://" + ip + ":" + str(PORT))
print("")
print("  Make sure phone & PC are on same WiFi")
print("  Press Ctrl+C to stop")
print("")

with socketserver.TCPServer(("0.0.0.0", PORT), Handler) as httpd:
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
