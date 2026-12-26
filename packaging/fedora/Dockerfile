FROM fedora:45
RUN dnf -y --setopt=install_weak_deps=False --setopt=zchunk=False \
    --disable-repo=fedora-cisco-openh264 install \
    python3.14 rpm-build desktop-file-utils file findutils binutils \
    libglvnd-glx libglvnd-egl libxkbcommon-x11 xcb-util-cursor xcb-util-wm xcb-util-keysyms xcb-util-image xcb-util-renderutil nss alsa-lib libXcomposite libXdamage libXrandr libXtst libXScrnSaver mesa-libgbm libdrm libwayland-client libwayland-cursor libwayland-egl fontconfig dejavu-sans-fonts at-spi2-core cups-libs libxkbfile libXext libXi libXfixes libXrender libXcursor libSM libICE mesa-dri-drivers libatomic \
    && dnf clean all
WORKDIR /src
CMD ["bash", "packaging/fedora/build.sh"]
