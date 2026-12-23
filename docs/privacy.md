# GrabIt browser extension privacy policy

GrabIt connects your browser to GrabIt for Windows on the same computer. No GrabIt account is required. The extension has no advertising or analytics and does not sell data.

## What the extension processes

- When you open the popup, GrabIt reads the current tab address to prefill the link field. On HTTP and HTTPS pages, a local script checks links, media elements and relevant page resources to offer download controls and identify the selected media.
- With **Ask before downloading** enabled, GrabIt examines new browser download events. It may pause a transfer and show its filename, size and source. The original website may already have received your browser's request.
- When you choose GrabIt, the extension sends the selected URL and applicable details such as filename, referring page, media type and quality to the desktop app over local HTTP on 127.0.0.1. Links can contain temporary access tokens. The extension does not request access to browser cookies.
- The popup requests desktop download status to display progress. The extension periodically reports its version, browser type, bundled installation status and prompt preference to the desktop app. These reports do not include page URLs or download history.

## Storage and network use

The browser stores preferences, theme and reload timing locally. Temporary confirmation identifiers and repair state use browser session storage. The desktop app retains download records on your computer, including links and paths. It contacts the requested sites and their media providers to retrieve content. They can see your network address and request details. The desktop app can also check GitHub for software updates. Browser stores handle updates for store installations.

## Your controls

Disable **Ask before downloading** for manual links only. Manage site access or remove the extension in your browser. Removing the extension clears its local settings. Remove records in GrabIt or use **Clear completed history** for completed items. Saved files remain on disk until you delete them.

For privacy questions, contact the maintainer through [GrabIt support](https://github.com/Dineth2006/grabit/issues). Issues are public. Leave out private links, access tokens, filenames and personal information.
