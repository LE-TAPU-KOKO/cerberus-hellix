"""Open the single-user workstation without running package managers."""

import argparse
import json
import threading
import webbrowser
from http.client import HTTPConnection, HTTPException
from pathlib import Path

import uvicorn

from .harness.pipeline import VERSION

PORT = 8731
URL = f"http://127.0.0.1:{PORT}/?v=0.25"


def running():
    connection = HTTPConnection("127.0.0.1", PORT, timeout=1)
    try:
        connection.request("GET", "/api/pipeline")
        response = connection.getresponse()
        data = json.loads(response.read(2048))
        return response.status == 200 and isinstance(data, dict) and data.get("version") == VERSION
    except (HTTPException, OSError, ValueError):
        return False
    finally:
        connection.close()


def main(*, training=False):
    url = URL + ("#range" if training else "")
    if not (Path(__file__).resolve().parents[1] / "studio/dist/index.html").is_file():
        raise SystemExit("Build Studio first with start.ps1.")
    if running():
        webbrowser.open(url)
        return
    server = uvicorn.Server(
        uvicorn.Config("hellix.api:app", host="127.0.0.1", port=PORT, access_log=False)
    )
    stopped = threading.Event()

    def open_when_ready():
        while not stopped.wait(0.2):
            if server.started and running():
                webbrowser.open(url)
                return

    threading.Thread(target=open_when_ready, daemon=True).start()
    print("Hellix Range ·" if training else "Hellix Protect ·", url, flush=True)
    print("Keep this window open. Stop any capture in Protect before pressing Ctrl+C.")
    try:
        server.run()
    finally:
        stopped.set()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--range", action="store_true", help="Open the offline simulation environments"
    )
    main(training=parser.parse_args().range)
