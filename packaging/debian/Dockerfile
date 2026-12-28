# Debian 13's cursor library requires glibc 2.38. Use the catalog baseline.
FROM ubuntu:22.04 AS x11
COPY x11-packages /tmp/x11-packages
RUN apt-get -o Acquire::Retries=3 update && apt-get install -y --no-install-recommends $(cat /tmp/x11-packages)
RUN set -eu; mkdir -p /portable/lib /portable/doc; \
    for pkg in $(cat /tmp/x11-packages); do \
        lib=$(dpkg-query -L "$pkg" | grep -E '/lib[^/]+\.so\.[0-9]+$'); \
        cp -L "$lib" /portable/lib/; \
        cp -L "/usr/share/doc/$pkg/copyright" "/portable/doc/$pkg.txt"; \
    done

FROM debian:trixie-slim
COPY --from=x11 /portable /portable
COPY dependencies /tmp/dependencies
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    python3-venv desktop-file-utils squashfs-tools curl ca-certificates $(cat /tmp/dependencies) \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
CMD ["bash", "packaging/debian/build.sh"]
