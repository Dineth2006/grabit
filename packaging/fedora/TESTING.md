# GrabIt for Fedora 45 Â· 1.4.0 preview · build 3

This unsigned test package is for an Intel or AMD x86-64 computer running standard Fedora 45 Workstation or KDE. It has not been tested on a physical desktop yet. If you use Silverblue, Kinoite, another atomic edition, ARM or an older Fedora release, stop here and tell the developer which edition you have.

## Before installing

Allow about 2 GB of free space and internet access for Fedora dependencies. Extract the entire ZIP into a new folder. Open a terminal in that folder. Run these commands one at a time.

```bash
cat /etc/fedora-release
uname -m
sha256sum -c *.rpm.sha256
```

Expect Fedora 45, x86_64 and an OK checksum. Compare the checksum with the one the developer sent separately. Only proceed if you trust the sender and both checks match. The package is unsigned. The checksum inside the ZIP only detects corruption.

## Install and launch

Quit any previous GrabIt preview first. Install through DNF and review the transaction before approving it.

```bash
sudo dnf install ./grabit-*.rpm
```

If you have the earlier Fedora preview, use `sudo dnf upgrade ./grabit-*.rpm` instead and reload your unpacked extension.

Search for GrabIt in the applications menu, or run `grabit` from your normal account. Never run the app with sudo. The packages come with Qt, Node and FFmpeg. DNF installs the matching Python runtime. No separate Python setup is needed.

## First launch

Choose a theme, folder and transfer limits in the setup guide. Browser choices are optional. Finish setup to save preferences and open the selected guides. Skip setup discards unsaved choices. Reopen it in Settings → Advanced. When upgrading from the earlier preview, existing preferences should be prefilled.

## Try these checks

- Launch GrabIt, close it, then launch again. Open it twice and check that one window stays active.
- Check text and icons in both themes. Resize, drag, maximize and restore the window. Note the display scaling if anything looks wrong.
- Select an empty download folder, then download a harmless public test file you have permission to use. Pause and resume a larger file. Confirm the saved size, open the folder and download the same file again to check the first copy remains intact.
- Schedule a transfer, quit and relaunch. Check that the schedule survives. Cancel it if you no longer need it.
- Try enabling Start at login, sign out and back in, then launch GrabIt. Confirm the window opens without a second instance. Disable Start at login after testing. Check completion notifications if supported by your desktop. Disable startup before uninstalling to remove the per-user login entry.
- Check Settings → Browser integration → Rescan for native Chrome, Chromium, Edge, Brave, Opera or Vivaldi. Flatpak and Snap editions may need manual setup and a browser-accessible copy of the extension. Firefox is not supported.
- Optionally try a public media link you may download. Note any missing audio, conversion errors or playback issues.
- Optional Chromium extension test: open Settings â†’ Browser integration â†’ Open folder. In a separate test browser profile, enable Developer mode and load the unpacked folder /opt/grabit/extension. Check that old downloads stay untouched. Confirm a new eligible download only enters the GrabIt queue when you select Download with GrabIt. Test Use browser and Cancel. Disable the extension immediately and report any unexpected transfer.
- Note slow startup, high CPU or memory usage, freezes, or a blank window. The tray depends on your desktop. In-app updates are still pending.

## Feedback

Run `bash diagnostics.sh` to print a short environment summary. It does not upload anything. Review the output and share it with the developer along with what you tried, what you expected and what happened. Include whether Graphics is Intel integrated or a separate GPU if known. Crop screenshots. Leave out personal paths, private URLs, account details and download history. Send no configuration files.

## Remove

Remove the unpacked extension from the browser if you loaded it. Quit GrabIt and run the following command.

```bash
sudo dnf remove grabit
```

Review the packages DNF proposes to remove. Personal downloads and user settings remain on disk. If you want to keep testing, save your settings. The default folders are ~/.config/grabit and ~/.local/share/grabit.
