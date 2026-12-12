"""Docker-HEALTHCHECK: /health über HTTP oder HTTPS abfragen."""
import os
import ssl
import sys
import urllib.request

port = os.environ.get("PORT", "8080")
for url, ctx in ((f"http://127.0.0.1:{port}/health", None),
                 (f"https://127.0.0.1:{port}/health", ssl._create_unverified_context())):
    try:
        urllib.request.urlopen(url, timeout=4, context=ctx)
        sys.exit(0)
    except Exception:
        pass
sys.exit(1)
