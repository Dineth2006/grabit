# Publishing GrabIt for Windows

The desktop updater follows stable releases of [Dineth2006/grabit](https://github.com/Dineth2006/grabit/releases).
A normal push does not release anything. A tag such as `v1.2.0` triggers
[the Windows workflow](.github/workflows/release.yml). The version must match
both `app/version.py` and `extension/manifest.json`.

## One-time setup on the signing PC

1. Install Python 3.14 x64, Node.js, Inno Setup 6.7 or later, and the GitHub CLI.
   Use the Windows account that initialized the signing key.
2. Prepare the local environment if it does not already exist.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
   ```

3. The initial key has already been generated on the development PC.
   The public key lives in `app/release_key.py`. Commit that file.
   The private seed is protected by Windows DPAPI under
   `%LOCALAPPDATA%\GrabIt-Release\signing.dpapi`. Keep it outside Git.
   Run `.\tools\signing.ps1 Initialize` to check that it matches the public key.
   The command refuses to replace an existing trust key.
4. In [repository settings](https://github.com/Dineth2006/grabit/settings/environments)
   create a GitHub environment called `release`. Restrict deployments to
   release tags and protect the `v*` tag namespace with a repository ruleset.
   Review the tagged workflow and signing code before approving releases.
5. Authenticate GitHub CLI as a repository administrator. Then run the upload
   command once from the project root to set the environment secret without
   printing it or pasting it into chat.

   ```powershell
   gh auth login
   .\tools\signing.ps1 Upload
   ```

The upload command writes `GRABIT_SIGNING_KEY` to the GitHub environment.
Run it only on the trusted signing PC. Keep an independent encrypted backup
in a trusted secret manager before distributing the first public build.
The DPAPI file alone is tied to your Windows profile. Losing the key prevents
signing future updates for installed copies. Do not replace the public key
without first planning a migration for those copies.

## Test locally

```powershell
.\tools\build.ps1
.\tools\signing.ps1 Sign
```

The build runs the desktop and updater tests, builds a clean PyInstaller
bundle, packages the extension, and compiles Setup. Signing creates
`update.json` next to the EXE and ZIP under `output\<version>\`.
Use a Windows test account to check clean install, upgrade, launch,
uninstall and both Windows appearance modes. For an upgrade test, start
with an older signed build and publish a higher version. Check that Later
does nothing and that approval preserves preferences and history.

## Publish

1. Set the same new three-part version in `app/version.py` and
   `extension/manifest.json`. Commit the source, tests, assets, workflow,
   tools and public key. Review staged files. Older project history tracks
   generated files under build, dist and output, so avoid staging everything.
2. Push the reviewed commit and tag it. For the first public release use
   the following commands once the commit is ready.

   ```powershell
   git push origin master
   git tag -a v1.2.0 -m "GrabIt 1.2.0"
   git push origin v1.2.0
   ```

3. Check [Actions](https://github.com/Dineth2006/grabit/actions) and approve
   the release job if your environment requires approval. The build job tests
   the code and uploads the EXE and ZIP. The publish job signs the manifest
   and creates a release containing all three assets. Never edit assets in
   place. Ship a new version for corrections.

## Two signatures

The updater verifies an Ed25519 signature using the public key bundled
in the installed app, then checks the installer length and SHA-256 before
launch. It checks at startup and every 12 hours while the packaged desktop
window is running. Manual checks are under Settings → About GrabIt.
The headless service alone does not present prompts. A running transfer
blocks installation until the user pauses it or it finishes and retries.

Windows publisher verification is separate. The current build is unsigned
for Windows and may show an unknown publisher warning. Once you have a
code-signing certificate installed in the current user's Personal store,
set `GRABIT_CERT_THUMBPRINT` and `GRABIT_TIMESTAMP_URL` before running
`tools/build.ps1`. The script signs the app and installer before generating
the release manifest. For hosted builds, integrate the certificate provider
into the build job before signing the installer and uploading artifacts.
The default GitHub workflow does not provision Windows certificates.

## Browser distribution

The installer includes an unpacked copy and a setup guide. Manual testers
must reload the extension after desktop updates. The ZIP is a separate
submission package for Chrome Web Store or Microsoft Edge Add-ons. Publish
each browser update through its store. The GitHub workflow does not
publish to either store. Review permissions, privacy disclosures and third-party
license notices before making a public release.

