"""Start the local PalGeo AI app after preparing its runtime dependencies."""
import argparse
from pathlib import Path
import socket
import subprocess
import sys
from threading import Thread
from time import monotonic, sleep
import webbrowser

import requests

from deployment import prepare, say

ROOT = Path(__file__).resolve().parent

def wait_until_ready(url, child):
    deadline = monotonic() + 60
    while child.poll() is None and monotonic() < deadline:
        try:
            if requests.get(url + "/_stcore/health", timeout=2).ok:
                return
        except requests.RequestException:
            pass
        sleep(.5)
    if child.poll() is None:
        child.terminate()
        child.wait(timeout=10)
    raise RuntimeError(f"Streamlit did not become ready at {url}. Check the server output above.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--accept-official", action="store_true", help="Cache official layers for local educational use")
    parser.add_argument("--retry", action="store_true", help="Ask about missing official layers and repeat the model smoke test")
    args = parser.parse_args()
    owned_services = []
    try:
        prepare(args.headless,args.accept_official,args.retry,owned_services)
        with socket.socket() as candidate:
            candidate.bind(("127.0.0.1",0))
            port = candidate.getsockname()[1]
        url = f"http://127.0.0.1:{port}"
        child = subprocess.Popen([sys.executable,"-m","streamlit","run",str(ROOT/"app.py"),
                                  "--server.address=127.0.0.1",f"--server.port={port}",
                                  "--server.headless=true","--browser.gatherUsageStats=false"],cwd=ROOT)
        wait_until_ready(url,child)
        say(f"PalGeo AI: {url}")
        if not args.headless:
            Thread(target=webbrowser.open,args=(url,),daemon=True).start()
        try:
            return child.wait()
        except KeyboardInterrupt:
            child.terminate()
            child.wait(timeout=10)
            return 0
    except Exception as exc:
        say(f"[Startup] {exc!r}")
        say("[Startup] Reopen run.bat to retry. If the problem persists, share the visible error with the project team.")
        return 1
    finally:
        for service in owned_services:
            if service.poll() is None:
                service.terminate()
                try:
                    service.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    service.kill()
                    service.wait()

if __name__ == "__main__":
    raise SystemExit(main())
