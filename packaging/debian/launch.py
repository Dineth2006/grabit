"""Run from a mounted or extracted AppDir using its private Python."""
import ctypes
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parent
if Path(sys.prefix) != root / "usr":
    raise SystemExit("GrabIt cannot locate its bundled Python runtime.")
bundle = root / "opt/grabit"
sys.path[:0] = [str(bundle), str(bundle / "vendor")]

# Resolve each X11 helper from the host first. Loading older copies over a
# newer desktop's X11 stack can crash Qt. Load dependencies before users,
# without changing the library search path inherited by other processes.
def load_x11_helpers():
    directory = root / "usr/x11"
    helpers = [
        "libX11-xcb.so.1", "libxcb-shm.so.0", "libxcb-render.so.0",
        "libxcb-shape.so.0", "libxcb-sync.so.1", "libxcb-xfixes.so.0",
        "libxcb-randr.so.0", "libxcb-xkb.so.1", "libxkbcommon-x11.so.0",
        "libxcb-util.so.1", "libxcb-image.so.0", "libxcb-render-util.so.0",
        "libxcb-keysyms.so.1", "libxcb-icccm.so.4", "libxcb-cursor.so.0",
    ]
    for name in helpers:
        try:
            ctypes.CDLL(name)
        except OSError:
            try:
                ctypes.CDLL(str(directory / name))
            except OSError:
                # A Wayland-only host may have no X11 stack at all.
                continue


if os.environ.get("DISPLAY") or os.environ.get("QT_QPA_PLATFORM") == "xcb":
    load_x11_helpers()

from app import browsers
from app.platforms import linux
from app.main import main


def prepare():
    image = Path(os.environ.pop("APPIMAGE", ""))
    mount = os.environ.pop("APPDIR", "")
    if image.is_absolute() and Path(mount).resolve() == root and image.is_file():
        linux.appimage_path = image
    else:
        linux.appimage_path = root / "AppRun"
    # Chrome keeps the path after the image is unmounted. Publish a complete
    # copy atomically, including when two processes start simultaneously.
    data = linux.profile_dirs()[1]
    data.mkdir(parents=True, exist_ok=True)
    target = data / ("extension-" + (root / "build-id").read_text().strip())
    if not target.is_dir():
        with TemporaryDirectory(dir=data) as tmp:
            staged = Path(tmp) / "extension"
            shutil.copytree(bundle / "extension", staged)
            try:
                staged.rename(target)
            except OSError:
                if not target.is_dir():
                    raise
    browsers.portable_extension = target


if __name__ == "__main__":
    prepare()
    raise SystemExit(main())
