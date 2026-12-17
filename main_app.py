
import subprocess
import sys
import threading
import time
from pathlib import Path

# Project root directory
ROOT = Path(__file__).parent

SERVICES = [
    "services/doctor/app.py",
    "services/patient/app.py",
    "services/billing/app.py",
    "services/notification/app.py",
    "services/appointment/app.py",
]

processes = []


def read_logs(name, process):
    """Read and display each service's output."""
    for line in process.stdout:
        print(f"[{name}] {line}", end="", flush=True)


def start_services():
    print("Starting all microservices...\n")

    for service in SERVICES:
        path = ROOT / service
        name = path.parent.name

        print(f"Starting {name}...")

        process = subprocess.Popen(
            [sys.executable, str(path)],
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )

        processes.append(process)

        # Separate log reader for each service
        thread = threading.Thread(
            target=read_logs,
            args=(name, process),
            daemon=True,
        )
        thread.start()

    print("\nAll services launched!")
    print("Press CTRL+C to stop all services.\n")

    try:
        while any(p.poll() is None for p in processes):
            time.sleep(1)

    except KeyboardInterrupt:
        print("\nStopping all services...")

    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()

        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()

        print("All services stopped.")


if __name__ == "__main__":
    start_services()
