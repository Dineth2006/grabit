#!/usr/bin/env bash
set -euo pipefail
cd /src
test "$(dpkg --print-architecture)" = amd64
bash packaging/stage.sh python3.13
pkg=packaging/debian
version=$(awk '/^Version:/ {print $2}' packaging/fedora/grabit.spec)-1
out=/out/debian
mkdir -p "$out"
deb=grabit_${version}_amd64.deb
image=GrabIt-${version}-x86_64.AppImage
app=/stage/AppDir
mkdir -p "$app"/{DEBIAN,opt,usr/bin}
mv /stage/grabit "$app/opt/"
sed '1s/python3.14/python3.13/;2c"""Use the packaged wheels and Debian standard library."""' /stage/grabit-launcher > "$app/usr/bin/grabit"
chmod 755 "$app/usr/bin/grabit"
install -Dm644 /stage/grabit.desktop "$app/usr/share/applications/grabit.desktop"
install -Dm644 "$app/opt/grabit/assets/grabit.png" "$app/usr/share/icons/hicolor/256x256/apps/grabit.png"
install -Dm644 LICENSE "$app/usr/share/doc/grabit/LICENSE"
{ printf 'GrabIt\nCopyright 2026 R.H.B.Dineth Indusara\nLicense: GPL-3.0-only (see LICENSE)\n\n'; cat THIRD_PARTY_NOTICES.md; } > "$app/usr/share/doc/grabit/copyright"
cat > "$app/DEBIAN/control" <<EOF
Package: grabit
Version: $version
Architecture: amd64
Section: net
Priority: optional
Maintainer: GrabIt contributors <grabit@users.noreply.github.com>
Installed-Size: $(du -sk "$app" | cut -f1)
Depends: python3.13, ca-certificates, $(tr ' ' '\n' < "$pkg/dependencies" | paste -sd, -)
Homepage: https://github.com/Dineth2006/grabit
Description: GrabIt desktop download manager
 Manage file and media downloads with optional Chromium integration.
EOF
dpkg-deb --root-owner-group -Zzstd -z6 --build "$app" "/stage/$deb"
mv "/stage/$deb" "$out/$deb"
rm "$app/DEBIAN/control" "$app/usr/bin/grabit"
rmdir "$app/DEBIAN"
cp -a /portable/lib "$app/usr/x11"
cp -a /portable/doc "$app/opt/grabit/x11-notices"
echo 'LINUX_PACKAGE = "appimage"' >> "$app/opt/grabit/app/version.py"
install -m755 "$pkg/AppRun" "$app/AppRun"
install -m644 "$pkg/launch.py" "$app/launch.py"
echo "$version" > "$app/build-id"
# Debian 13's interpreter needs glibc 2.38. Use relocatable CPython only
# for the AppImage, leaving the DEB on the distro's Python.
python_archive=/stage/cpython.tar.gz
if [[ -n "${APPIMAGE_PYTHON:-}" ]]; then
    cp "$APPIMAGE_PYTHON" "$python_archive"
else
    curl -fsSL --retry 3 'https://releases.astral.sh/github/python-build-standalone/releases/download/20261026/cpython-3.13.18%2B20261026-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz' -o "$python_archive"
fi
echo "df15fe60d3ff55bf9dcf25824b5572756bb8816ff93865a273d3301d7066a8b7  $python_archive" | sha256sum -c -
tar -xzf "$python_archive" -C "$app/usr" --strip-components=1 \
    --exclude='python/lib/python3.13/site-packages' \
    --exclude='python/lib/python3.13/ensurepip' \
    --exclude='python/lib/python3.13/lib-dynload/_tkinter*' \
    python/bin/python3.13 python/lib/libpython3.13.so.1.0 python/lib/python3.13
"$app/usr/bin/python3.13" -ISB -c 'import ssl, sqlite3, sys; assert sys.prefix == "/stage/AppDir/usr"'
cp /stage/grabit.desktop "$app/grabit.desktop"
cp "$app/opt/grabit/assets/grabit.png" "$app/grabit.png"
ln -s grabit.png "$app/.DirIcon"
ln -s ../../AppRun "$app/usr/bin/grabit"
runtime=/stage/runtime
if [[ -n "${APPIMAGE_RUNTIME:-}" ]]; then
    cp "$APPIMAGE_RUNTIME" "$runtime"
else
    curl -fsSL --retry 3 -H 'Accept: application/octet-stream' \
        https://api.github.com/repos/AppImage/type2-runtime/releases/assets/657374641 -o "$runtime"
fi
echo "617aa77314d57c8b8e4fae9c3f0b35af7b30d5529cb69e98f64f92510ed98a46  $runtime" | sha256sum -c -
mksquashfs "$app" /stage/data -noappend -all-root -comp zstd -Xcompression-level 7 -b 1M -no-progress
cat "$runtime" /stage/data > "/stage/$image"
chmod 755 "/stage/$image"
mv "/stage/$image" "$out/$image"
cd "$out"
for file in "$deb" "$image"; do
    sha256sum "$file" > "$file.sha256"
    sha256sum -c "$file.sha256"
done
