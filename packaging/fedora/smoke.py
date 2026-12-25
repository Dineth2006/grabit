"""Run as a normal user on an isolated Fedora test desktop after installing the RPM."""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time
from urllib.request import urlopen


def launch(profile):
    port_file = profile / "api_port.txt"
    port_file.unlink(missing_ok=True)
    start = time.monotonic()
    process = subprocess.Popen(["grabit"])
    try:
        for _ in range(200):
            if process.poll() is not None:
                raise RuntimeError(f"GrabIt exited at startup with status {process.returncode}")
            if port_file.exists() and port_file.stat().st_size:
                break
            time.sleep(.1)
        port = int(port_file.read_text())
        with urlopen(f"http://127.0.0.1:{port}/api/list", timeout=5) as response:
            body = json.load(response)
        assert body["version"] == "1.4.0" and not body["downloads"]
        print("API ready after %.2f seconds" % (time.monotonic() - start))
        time.sleep(4)
        assert process.poll() is None
        subprocess.run(["grabit", "--service"], timeout=12, check=True)
        assert process.poll() is None and int(port_file.read_text()) == port
        print("Second launch reused the running instance")
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=5)


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        profile = Path(folder)
        os.environ.update(GRABIT_DATA=folder, GRABIT_DEST=str(profile / "files"))
        launch(profile)
        launch(profile)
        print("Restart after abrupt termination passed")
