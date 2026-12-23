# GrabIt store submission guide

## First submission

1. Review the privacy text, support address and screenshots. Publish the privacy policy at an accessible public URL before listing. Confirm that the matching Windows installer is available for reviewers.
2. Sign in to the [Chrome Web Store dashboard](https://chrome.google.com/webstore/devconsole) and [Microsoft Partner Center](https://partner.microsoft.com/dashboard/microsoftedge/overview) with the respective developer accounts. Create each product independently.
3. Upload only the inner GrabIt-Extension-VERSION.zip. The outer kit contains supporting materials. Use icon.png and the two 1280 × 800 screenshots rendered with example downloads. Use the 440 × 280 promotional tile and 1400 × 560 marquee where appropriate. Choose a productivity or tools category. Supply the dashboard's required contact, privacy and regional disclosures. Review the live dashboard for any additional assets.
4. Verify both installations in clean browser profiles before submission. Check for permission warnings and test approval, cancellation and manual mode. Submit for review. Record the approved public extension IDs separately from API credentials.
5. Set the approved IDs in STORE_IDS in app/browsers.py for the next desktop build. Edge uses Edge Add-ons. Other detected browsers use the Chrome Web Store when configured. Keep manual setup available. Verify each link and remove duplicate unpacked copies when moving to the store.

## Listing copy

**Name** — GrabIt

**Summary** — Send file and media links to GrabIt and follow downloads from your browser.

**Description**

Choose which downloads go to GrabIt for Windows. Send a link from the toolbar, select media quality when available and follow transfer progress without switching windows.

Turn on Ask before downloading to pause eligible browser downloads. Choose Download with GrabIt, Use browser or Cancel. Turn it off to send links manually. Small files can finish before the browser can pause them.

Requires GrabIt for Windows running on the same computer. Download it from https://github.com/Dineth2006/grabit/releases/latest. Use only for files you have permission to download. Availability depends on the source website.

**Single purpose** — Send user-approved downloads to the local GrabIt desktop manager and display their progress.

## Permissions and review notes

| Access | Why GrabIt needs it |
| --- | --- |
| activeTab | Prefill the toolbar with the active page URL and request the selected media source. |
| downloads | Detect eligible new transfers, show details, pause and resume or cancel according to the user's choice. |
| storage | Keep browser preferences and theme, session-only confirmation state and reload timing. |
| alarms | Wake the extension to refresh its local status when the background worker sleeps. |
| 127.0.0.1 | Reach the running Windows app on its local API ports 8787–8796. |
| HTTP and HTTPS page scripts | Offer link and media actions across websites. Inspect relevant page elements and media URLs locally. |

Declare access to website content, URLs, browsing activity and download interactions as applicable to each store's forms. Review docs/privacy.md against the final package. All executable extension code is bundled. There is no remote code or analytics.

Reviewers can start the Windows app, open the toolbar popup, check Connected and paste a small public file URL they control. Choose Start download and verify the transfer in the desktop queue. With prompts on, initiate a larger file from the browser and choose Use browser. Confirm the desktop queue stays unchanged. Repeat with Cancel and Download with GrabIt. No account is needed.

## Optional automated updates

These jobs are off by default. Configure only after the corresponding first listing is live. Use the protected release environment for secrets and repository variables for switches. Never commit credentials.

| Store | Repository variable set to true | Environment secrets |
| --- | --- | --- |
| Chrome | GRABIT_CHROME_STORE | CHROME_PUBLISHER_ID, CHROME_EXTENSION_ID, CHROME_CLIENT_ID, CHROME_CLIENT_SECRET, CHROME_REFRESH_TOKEN |
| Edge | GRABIT_EDGE_STORE | EDGE_PRODUCT_ID, EDGE_CLIENT_ID, EDGE_API_KEY |

Use the [Chrome Web Store API](https://developer.chrome.com/docs/webstore/using-api) with webstore OAuth scope and [Edge Add-ons API](https://learn.microsoft.com/en-us/microsoft-edge/extensions/update/api/using-addons-api) with v1.1 credentials. The Partner Center product ID may differ from the public extension ID.

After the GitHub release succeeds, each enabled job uses the same tested extension ZIP and checks the tag against its manifest. Store review and rollout are independent of GitHub. Check each dashboard after submission. If a job fails, inspect draft and review status before retrying that job. Disable the corresponding switch to stop future automatic submissions.

Run python -m tools.release package followed by python -m tools.store_kit from the project environment to regenerate the kit.
