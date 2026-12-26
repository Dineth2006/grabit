FROM debian:trixie-slim
COPY dependencies /tmp/dependencies
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    python3-venv desktop-file-utils squashfs-tools curl ca-certificates $(cat /tmp/dependencies) \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
CMD ["bash", "packaging/debian/build.sh"]
