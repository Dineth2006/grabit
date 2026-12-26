"""Run from a mounted or extracted AppDir using its private Python."""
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
