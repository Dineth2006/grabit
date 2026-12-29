"""Release identity shared by the desktop app, installer and updater."""

__version__ = "1.4.4"
AUTHOR = "R.H.B.Dineth Indusara"
PREVIEW = ""
LINUX_PACKAGE = None


def linux_artifacts(version):
    return {
        "rpm": f"grabit-{version}-1.fc45.x86_64.rpm",
        "deb": f"grabit_{version}-1_amd64.deb",
        "appimage": f"GrabIt-{version}-1-x86_64.AppImage",
    }

GITHUB_REPO = "Dineth2006/grabit"
