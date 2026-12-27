# Fedora preview build

Use Docker Desktop with its Linux engine and an x86-64 host. From the repository root in PowerShell run

```powershell
New-Item -ItemType Directory -Force output | Out-Null
docker build -t grabit-builder:fc45 packaging/fedora
docker run --rm -v "${PWD}:/src:ro" -v "${PWD}/output:/out" grabit-builder:fc45
```

The container uses Python 3.14 and a private wheel directory. The spec must match the desktop version and preview suffix. The Windows release version, signing credentials and user profiles are not required. Supply PIP_NO_INDEX=1 and PIP_FIND_LINKS=/src/build/fedora-wheels if using a local Linux Python 3.14 wheel cache.

The build outputs an RPM and SHA-256 file in output/fedora/x86_64 and creates a tester ZIP in output/fedora. Run kit.py with an existing RPM path to recreate the ZIP using Python 3.11 or newer.

Test the RPM on an isolated Fedora 45 desktop. Install with DNF, validate the desktop file, run rpm -V grabit and launch as a regular user. Run python3.14 packaging/fedora/smoke.py to test local API startup, single-instance handling and recovery from forced termination. This uses a temporary profile and ends only its own test launches. For a container test, run Xvfb with a 1366x768 display as a non-root user. Keep WebEngine sandboxing enabled. Check graphics and real browser integration on hardware.

Before wider distribution, review project and dependency license terms, provide the required notices and source materials, and set up RPM signing. GrabIt uses GPL-3.0-only. Check the combined RPM license expression against the bundled component inventory before distribution. The private test build has no RPM signature. Do not publish the preview as a stable update.
