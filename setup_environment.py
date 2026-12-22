"""Install and verify the pinned Windows environment, once per lock change."""
import hashlib
import importlib.metadata
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
LOCK = ROOT / "requirements-windows.lock.txt"

def main():
    lock_bytes = LOCK.read_bytes()
    pins = dict(line.split("==", 1) for line in lock_bytes.decode("ascii").splitlines() if line)
    stamp = Path(sys.prefix) / "palgeo-lock.sha256"
    digest = hashlib.sha256(lock_bytes).hexdigest()
    versions = {dist.metadata["Name"].lower().replace("_","-"): dist.version
                for dist in importlib.metadata.distributions()}
    satisfied = all(versions.get(name.lower().replace("_","-")) == version for name,version in pins.items())
    if satisfied and stamp.is_file() and stamp.read_text() == digest:
        print("[Dependencies] Pinned environment ready.", flush=True)
        return 0
    if "pip" not in versions:
        print("[Dependencies] Restoring pip after an interrupted virtual environment setup.", flush=True)
        if subprocess.call([sys.executable,"-m","ensurepip","--upgrade"]):
            print("[Dependencies] Could not restore pip. Repair the Python installation and reopen run.bat.", flush=True)
            return 1
    if not satisfied:
        print("[Dependencies] Installing pinned Windows packages into .venv. This may take several minutes.", flush=True)
        if subprocess.call([sys.executable,"-m","pip","install","--disable-pip-version-check",
                            "--only-binary=:all:","--timeout","20","--retries","2","-r",str(LOCK)]):
            print("[Dependencies] Installation failed. Check the pip error above and your connection, then reopen run.bat.", flush=True)
            return 1
    if subprocess.call([sys.executable,"-m","pip","check"]):
        print("[Dependencies] Compatibility check failed. See pip's dependency details above.", flush=True)
        return 1
    stamp.write_text(digest, encoding="ascii")
    print("[Dependencies] Pinned packages installed and verified.", flush=True)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
