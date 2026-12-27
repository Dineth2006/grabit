# Code signing policy

GrabIt is maintained by [R.H.B.Dineth Indusara (@Dineth2006)](https://github.com/Dineth2006).
Download public releases from [GitHub Releases](https://github.com/Dineth2006/grabit/releases).

## Status and scope

GrabIt has prepared a Windows signing workflow. Foundation approval and
production signing are pending. Earlier unsigned builds remain unsigned.
For releases actually signed under the proposed arrangement, the attribution is

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org/).

Only GrabIt.exe and its Windows setup executable are submitted individually.
The Windows installer includes third-party binaries under their own licenses.
The extension, Linux packages, upstream dependencies and historical binaries
are outside this signing policy. The desktop updater independently verifies
a project-signed release manifest. That signature does not establish a Windows publisher.

## Responsibilities

| Role | Member | Responsibility |
| --- | --- | --- |
| Author and committer | [Dineth2006](https://github.com/Dineth2006) | Maintain the repository, source code and build scripts. |
| Reviewer | [Dineth2006](https://github.com/Dineth2006) | Review outside contributions, dependencies and workflow changes before merging. |
| Release approver | [Dineth2006](https://github.com/Dineth2006) | Check the source revision, workflow, version and artifacts before manually approving each signing request. |

This is a single-maintainer project. These roles do not imply independent review.
All team members must use MFA on GitHub and SignPath. The automation account
may submit requests only. It must not approve them. Report suspicious files
through [GitHub issues](https://github.com/Dineth2006/grabit/issues) with
the download source, version, SHA-256 and warning text. Remove private URLs,
tokens and personal file paths first.

## Privacy policy

GrabIt saves preferences, download history, URLs, destinations and resume data
on the user's device. The optional extension reads page and download information
to identify links and communicate with GrabIt over the local loopback interface.
It can pass the selected URL, filename, media quality and referring page.
Link checks can contact a source before a transfer starts. Playlist discovery
and media processing use yt-dlp and may contact the selected site's APIs,
redirect targets and media hosts. Those services receive network information
such as the IP address and requested URLs. Their privacy policies apply.
See [Google's privacy policy](https://policies.google.com/privacy) for YouTube.

Automatic or manual update checks contact GitHub. Automatic checks can be
disabled in Settings under About GrabIt. See the [GitHub privacy statement](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement)
and [local data details](../README.md#privacy-and-local-data). Signing is a
build-time operation. GrabIt does not send users' download queues to SignPath.

## Verifying a Windows release

For a release described as signed, inspect Digital Signatures in Properties on
both setup and the installed GrabIt.exe. Check the signature, publisher and
timestamp. If the publisher differs from the announced identity or the signature
is missing or invalid, stop and report it before installing.
