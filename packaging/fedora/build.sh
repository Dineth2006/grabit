#!/usr/bin/env bash
set -euo pipefail
cd /src
bash packaging/stage.sh python3.14
mkdir -p /out/fedora
sed 's/\r$//' "packaging/fedora/grabit.spec" > /stage/grabit.spec
rpmbuild -bb --define "_rpmdir /out/fedora" /stage/grabit.spec
cd /out/fedora/x86_64
file=$(rpmspec -q --qf '%{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}.rpm' /stage/grabit.spec)
sha256sum "$file" > "$file.sha256.tmp"
mv "$file.sha256.tmp" "$file.sha256"
python3.14 /src/packaging/fedora/kit.py "$file"
