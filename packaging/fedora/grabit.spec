# Preserve prebuilt wheel binaries, runtime paths and Qt plugins.
%global __os_install_post %{nil}
%global debug_package %{nil}
%global _build_id_links none
%global _binary_payload w6.zstdio
Name: grabit
Version: 1.4.0~alpha1
Release: 4%{?dist}
Summary: GrabIt desktop download manager (Linux preview)
License: LicenseRef-GrabIt
URL: https://github.com/Dineth2006/grabit
ExclusiveArch: x86_64
AutoReqProv: no
Requires: python3.14
Requires: libglvnd-glx libglvnd-egl libxkbcommon-x11 xcb-util-cursor xcb-util-wm xcb-util-keysyms xcb-util-image xcb-util-renderutil nss alsa-lib libXcomposite libXdamage libXrandr libXtst libXScrnSaver mesa-libgbm libdrm libwayland-client libwayland-cursor libwayland-egl fontconfig dejavu-sans-fonts at-spi2-core cups-libs libxkbfile libXext libXi libXfixes libXrender libXcursor libSM libICE mesa-dri-drivers libatomic
Requires: xdg-utils libnotify

%description
A desktop manager for direct and media downloads, with an optional
Chromium extension and confirmation before browser transfers.

%install
install -d %{buildroot}/opt
cp -a /stage/grabit %{buildroot}/opt/
install -Dm755 /stage/grabit-launcher %{buildroot}%{_bindir}/grabit
install -Dm644 /stage/grabit.desktop %{buildroot}%{_datadir}/applications/grabit.desktop
install -Dm644 /stage/grabit/assets/grabit.png %{buildroot}%{_datadir}/icons/hicolor/256x256/apps/grabit.png

%files
%defattr(-,root,root,-)
/opt/grabit
%{_bindir}/grabit
%{_datadir}/applications/grabit.desktop
%{_datadir}/icons/hicolor/256x256/apps/grabit.png
