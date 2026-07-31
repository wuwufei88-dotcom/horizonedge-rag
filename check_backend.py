"""Backend readiness probe for start.bat. Prints READY/WAITING, exits 0/1."""
import sys
import urllib.request

try:
    urllib.request.urlopen("http://localhost:8000/api/system/status", timeout=2)
    print("READY")
    sys.exit(0)
except Exception:
    print("WAITING")
    sys.exit(1)
