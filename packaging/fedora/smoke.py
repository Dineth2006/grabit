"""Run as a normal user on an isolated Linux desktop with a package or AppImage."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.request import urlopen


def launch(profile, executable):
    port_file = profile / "api_port.txt"
    port_file.unlink(missing_ok=True)
    start = time.monotonic()
    process = subprocess.Popen([executable], start_new_session=True)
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
        assert body["version"] == "1.4.4" and not body["downloads"]
        print("API ready after %.2f seconds" % (time.monotonic() - start))
        time.sleep(4)
        assert process.poll() is None
        if os.environ.get("GRABIT_CHECK_WINDOW") == "1":
            window = subprocess.check_output(["xwininfo", "-name", "GrabIt"], timeout=5, text=True)
            assert "Map State: IsViewable" in window, window
            print("GrabIt window is visible")
        subprocess.run([executable, "--service"], timeout=12, check=True)
        assert process.poll() is None and int(port_file.read_text()) == port
        print("Second launch reused the running instance")
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        profile = Path(folder)
        os.environ.update(GRABIT_DATA=folder, GRABIT_DEST=str(profile / "files"))
        os.environ.update(XDG_DATA_HOME=str(profile / "data"), XDG_CONFIG_HOME=str(profile / "config"))
        executable = sys.argv[1] if len(sys.argv) == 2 else "grabit"
        launch(profile, executable)
        launch(profile, executable)
        if executable.endswith(".AppImage"):
            manifests = list((profile / "data/grabit").glob("extension-*/manifest.json"))
            assert len(manifests) == 1 and json.loads(manifests[0].read_text())["version"] == "1.4.4"
            print("Browser extension persisted outside the mount")
        print("Restart after abrupt termination passed")
