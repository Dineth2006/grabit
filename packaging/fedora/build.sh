#!/usr/bin/env bash
set -euo pipefail
cd /src
# Use a pristine staging area so a new build cannot inherit stale files.
test ! -e /stage/grabit || { echo "Start a fresh build container." >&2; exit 1; }
pkg=packaging/fedora
dest=/stage/grabit
mkdir -p "$dest"/{app/platforms,assets,extension} /out/fedora
python3.14 -m venv /venv
/venv/bin/python -m pip install --only-binary=:all: --no-compile --disable-pip-version-check \
    -r requirements.txt -c "$pkg/requirements.lock" --target "$dest/vendor"
# Omit developer headers, npm and pip command wrappers from the runtime.
rm -rf /stage/grabit/vendor/bin /stage/grabit/vendor/nodejs_wheel/{include,lib,share}
rm -f /stage/grabit/vendor/nodejs_wheel/bin/{npm,npx,corepack}
install -m644 app/*.py "$dest/app/"
install -m644 app/platforms/*.py "$dest/app/platforms/"
cp -R app/fonts app/ui "$dest/app/"
find "$dest/app" -type f -exec chmod 644 {} +
install -m644 assets/grabit.png assets/Node-LICENSE.txt "$dest/assets/"
install -m644 extension/*.{js,html,css,json,png,ttf,txt} "$dest/extension/"
# Give the staged preview its own identity without changing the stable source version.
python3.14 - <<'PY'
from pathlib import Path
import json, re
pkg = Path("/stage/grabit")
spec = Path("packaging/fedora/grabit.spec").read_text()
version, preview = re.search(r"^Version: (\S+)~(\w+)$", spec, re.M).groups()
p = pkg / "app/version.py"
p.write_text(re.sub(r'^__version__ = .*', f'__version__ = "{version}"', p.read_text(), flags=re.M))
p = pkg / "extension/manifest.json"
manifest = json.loads(p.read_text())
manifest.update(version=version, version_name=f"{version} {preview}")
p.write_text(json.dumps(manifest, indent=2))
PY
sed 's/\r$//' "$pkg/grabit" > /stage/grabit-launcher
sed 's/\r$//' "$pkg/grabit.desktop" > /stage/grabit.desktop
desktop-file-validate /stage/grabit.desktop
find "$dest" -type d -exec chmod 755 {} +
find "$dest" -type f -exec chmod u+rw,go+r,go-w {} +
PYTHONPATH="$dest:$dest/vendor" python3.14 -SB -c 'from app import main; from app.ytdlp import media_runtimes, ffmpeg_exe; assert media_runtimes() and ffmpeg_exe()'
sed 's/\r$//' "$pkg/grabit.spec" > /stage/grabit.spec
rpmbuild -bb --define "_rpmdir /out/fedora" /stage/grabit.spec
cd /out/fedora/x86_64
file=$(rpmspec -q --qf '%{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}.rpm' /stage/grabit.spec)
sha256sum "$file" > "$file.sha256.tmp"
mv "$file.sha256.tmp" "$file.sha256"
python3.14 /src/packaging/fedora/kit.py "$file"
