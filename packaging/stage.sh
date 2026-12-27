#!/usr/bin/env bash
set -euo pipefail
cd /src
# Use a pristine staging area so a new build cannot inherit stale files.
test ! -e /stage/grabit || { echo "Start a fresh build container." >&2; exit 1; }
pkg=packaging/fedora
python=$1
dest=/stage/grabit
mkdir -p "$dest"/{app/platforms,assets,extension}
"$python" -m venv /venv
/venv/bin/python -m pip install --only-binary=:all: --no-compile --disable-pip-version-check \
    -r requirements.txt -c "$pkg/requirements.lock" --target "$dest/vendor"
# Omit developer headers, npm and pip command wrappers from the runtime.
rm -rf /stage/grabit/vendor/bin /stage/grabit/vendor/nodejs_wheel/{include,lib,share}
rm -f /stage/grabit/vendor/nodejs_wheel/bin/{npm,npx,corepack}
install -m644 LICENSE THIRD_PARTY_NOTICES.md "$dest/"
install -m644 app/*.py "$dest/app/"
install -m644 app/platforms/*.py "$dest/app/platforms/"
cp -R app/fonts app/ui "$dest/app/"
find "$dest/app" -type f -exec chmod 644 {} +
install -m644 assets/grabit.png assets/Node-LICENSE.txt "$dest/assets/"
install -m644 LICENSE THIRD_PARTY_NOTICES.md "$dest/extension/"
install -m644 extension/*.{js,html,css,json,png,ttf,txt} "$dest/extension/"
# Record the package format without guessing from the host distribution.
"$python" - "$1" <<'PY'
from pathlib import Path
import json, re, sys
from app.version import __version__, PREVIEW
pkg = Path("/stage/grabit")
spec = Path("packaging/fedora/grabit.spec").read_text()
expected = __version__ + ("~" + PREVIEW if PREVIEW else "")
if re.search(r"^Version: (\S+)", spec, re.M)[1] != expected:
    raise SystemExit("RPM spec and desktop versions must agree")
kind = "rpm" if sys.argv[1] == "python3.14" else "deb"
with (pkg / "app/version.py").open("a") as stream:
    print(f'\nLINUX_PACKAGE = "{kind}"', file=stream)
p = pkg / "extension/manifest.json"
manifest = json.loads(p.read_text())
if manifest["version"] != __version__:
    raise SystemExit("Extension and desktop versions must agree")
if PREVIEW:
    manifest["version_name"] = f"{__version__} {PREVIEW}"
    p.write_text(json.dumps(manifest, indent=2))
PY
(cd /stage && QTWEBENGINE_DISABLE_SANDBOX=1 PYTHONPATH="$dest:$dest/vendor:/src" "$python" -SB -m unittest discover -s /src/tests)
sed 's/\r$//' "$pkg/grabit" > /stage/grabit-launcher
sed 's/\r$//' "$pkg/grabit.desktop" > /stage/grabit.desktop
desktop-file-validate /stage/grabit.desktop
find "$dest" -type d -exec chmod 755 {} +
find "$dest" -type f -exec chmod u+rw,go+r,go-w {} +
PYTHONPATH="$dest:$dest/vendor" "$python" -SB -c 'from app import main; from app.ytdlp import media_runtimes, ffmpeg_exe; assert media_runtimes() and ffmpeg_exe()'
