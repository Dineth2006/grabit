# GrabIt licensing and third-party notices

Copyright 2026 R.H.B.Dineth Indusara. GrabIt is free software. You may
redistribute and modify it under version 3 only of the GNU General Public
License as published by the Free Software Foundation. GrabIt comes without
any warranty, including implied warranties of merchantability or fitness
for a particular purpose. See LICENSE for the complete terms.

GrabIt source and build scripts: https://github.com/Dineth2006/grabit
Use the tag matching the installed version. The separate browser extension
contains GrabIt's own JavaScript, HTML and CSS and the Inter font. The desktop
components below are not included in that extension.

## Font

Inter, copyright The Inter Project Authors, is distributed under the SIL
Open Font License 1.1. See OFL.txt in the extension or the Windows licenses folder.

## Desktop dependencies

These works retain their own copyright and licensing terms. This index
identifies principal components and upstream sources. It does not relicense
dependencies or replace their notices.

| Component | License information and upstream source |
| --- | --- |
| CPython | [Python Software Foundation license and notices](https://docs.python.org/3/license.html). AppImage uses [Astral python-build-standalone 20261026](https://github.com/astral-sh/python-build-standalone/releases/tag/20261026), CPython 3.13.18. |
| Qt, Qt WebEngine, Qt for Python (PySide6), Shiboken | [Qt open source licenses](https://www.qt.io/development/open-source-lgpl-obligations), [Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html), [Qt source](https://download.qt.io/archive/qt/), [Chromium credits](https://doc.qt.io/qt-6/qtwebengine-licensing.html) |
| Requests, urllib3, certifi, charset-normalizer, idna | [Apache-2.0](https://github.com/psf/requests), [MIT](https://github.com/urllib3/urllib3), [MPL-2.0](https://github.com/certifi/python-certifi), [MIT](https://github.com/jawah/charset_normalizer), [BSD](https://github.com/kjd/idna) |
| yt-dlp, yt-dlp-ejs | [yt-dlp and dependency notices](https://github.com/yt-dlp/yt-dlp#license), [EJS](https://github.com/yt-dlp/ejs) |
| Node.js | [Node.js source](https://github.com/nodejs/node), MIT and other terms in Node-LICENSE.txt |
| FFmpeg, imageio-ffmpeg | [FFmpeg licensing](https://ffmpeg.org/legal.html), [source](https://ffmpeg.org/download.html), [imageio-ffmpeg wrapper](https://github.com/imageio/imageio-ffmpeg) (BSD). The bundled Windows FFmpeg build enables GPL and version 3. Its codecs retain applicable upstream licenses. |
| Mutagen | [GPL-2.0-or-later](https://github.com/quodlibet/mutagen) |
| cryptography, PyCryptodome, curl_cffi | [Apache-2.0 or BSD](https://github.com/pyca/cryptography), [public domain and BSD](https://github.com/Legrandin/pycryptodome), [curl_cffi and bundled dependencies](https://github.com/lexiforest/curl_cffi) |
| PyInstaller bootloader (Windows) | [GPL with distribution exception](https://pyinstaller.org/en/stable/license.html) |
| X11 support (AppImage only) | Selected Ubuntu 22.04 libraries from libxkbcommon, libX11, libxcb and xcb-util packages. See opt/grabit/x11-notices inside the image for individual copyright and license terms and [the package list](https://github.com/Dineth2006/grabit/blob/v1.4.3/packaging/debian/x11-packages). |
| AppImage runtime (AppImage only) | [Type 2 runtime](https://github.com/AppImage/type2-runtime) |

For component versions and bundled notices, see the Windows licenses folder
or the Linux vendor directory and its package metadata. Windows includes
Node-LICENSE.txt in licenses and Linux includes it in assets.
