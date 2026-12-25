#!/usr/bin/env bash
# Read-only summary. Never collect URLs, hostnames, filenames or profile contents.
cat /etc/fedora-release
printf 'Architecture    %s\n' "$(uname -m)"
printf 'Kernel          %s\n' "$(uname -r)"
printf 'Desktop         %s\n' "${XDG_CURRENT_DESKTOP:-unknown}"
printf 'Session         %s\n' "${XDG_SESSION_TYPE:-unknown}"
awk '/^MemTotal:/ {printf "RAM             %.1f GiB\n", $2/1048576}' /proc/meminfo
printf 'Packages\n'
rpm -q grabit python3.14 mesa-dri-drivers
if rpm -q grabit >/dev/null; then
    if rpm -V grabit >/dev/null 2>&1; then
        echo "Package files verified"
    else
        echo "Package file verification failed"
    fi
fi
