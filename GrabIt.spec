# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path
from PyInstaller.utils.hooks import collect_all, copy_metadata
import nodejs_wheel
from PyInstaller.utils.hooks import collect_delvewheel_libs_directory

_curl_data, _curl_bins = collect_delvewheel_libs_directory("curl_cffi")

# bundles the ffmpeg.exe shipped with imageio-ffmpeg (needed by yt-dlp merges)
_ff_datas, _ff_bins, _ff_hi = collect_all('imageio_ffmpeg')
_node = Path(nodejs_wheel.__file__).parent / 'node.exe'
_media_data = (copy_metadata('nodejs-wheel-binaries') + copy_metadata('yt-dlp-ejs') + copy_metadata('curl-cffi')
               + [('assets/Node-LICENSE.txt', 'nodejs_wheel')])


a = Analysis(
    ['entry.py'],
    pathex=[],
    binaries=_ff_bins + _curl_bins + [(str(_node), 'nodejs_wheel')],
    datas=[('app/ui', 'app/ui'), ('app/fonts', 'app/fonts'), ('assets/grabit.ico', 'assets')] + _curl_data + _ff_datas + _media_data,
    hiddenimports=_ff_hi + ['yt_dlp_ejs.yt.solver', 'yt_dlp.networking._curlcffi', 'curl_cffi.requests'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='GrabIt',
    icon='assets/grabit.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='GrabIt',
)
