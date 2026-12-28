FROM ubuntu:22.04
COPY dependencies /tmp/dependencies
RUN apt-get -o Acquire::Retries=3 update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    python3 xvfb xauth x11-utils $(sed 's/t64//g' /tmp/dependencies) \
    && useradd -m tester
USER tester
WORKDIR /tmp
# Only the offline container needs this. Production runs with the normal Qt sandbox.
ENV QTWEBENGINE_DISABLE_SANDBOX=1 QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu GRABIT_CHECK_WINDOW=1
CMD ["bash", "-ec", "cp /out/*.AppImage ./test.AppImage; chmod +x test.AppImage; ./test.AppImage --appimage-extract >/dev/null; xvfb-run -a python3 /pkg/fedora/smoke.py /tmp/squashfs-root/AppRun"]
