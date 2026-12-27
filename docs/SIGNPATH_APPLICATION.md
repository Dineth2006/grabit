# GrabIt SignPath application

[Application form](https://signpath.org/apply) | [Foundation terms](https://signpath.org/terms) | [GitHub integration](https://docs.signpath.io/trusted-build-systems/github)

## Application details

| Field | Value |
| --- | --- |
| Project | GrabIt |
| Maintainer | R.H.B.Dineth Indusara (Dineth2006) |
| Repository | https://github.com/Dineth2006/grabit |
| License | GPL-3.0-only, https://github.com/Dineth2006/grabit/blob/master/LICENSE |
| Public downloads | https://github.com/Dineth2006/grabit/releases |
| Code signing policy and privacy | https://github.com/Dineth2006/grabit/blob/master/docs/CODE_SIGNING.md |
| Build | https://github.com/Dineth2006/grabit/blob/master/.github/workflows/release.yml |
| Requested files | GrabIt.exe and GrabIt-Setup-VERSION.exe |
| Suggested project slug | grabit |

### Application description

GrabIt is a desktop download manager for Windows and Linux with a Chromium
extension. It supports direct downloads, scheduled batches and user-selected
playlist entries. I maintain the public repository and release workflow.
I am requesting Windows Authenticode signing for the GrabIt executable built
with PyInstaller and its Inno Setup installer. Both are built in GitHub Actions
from the same source revision. I will review and approve each signing request.
The installer bundles open-source runtimes and media utilities, including Qt,
Python, Node.js and FFmpeg. I am requesting signatures only for GrabIt's two
Windows artifacts. I am currently the sole maintainer and would like confirmation
that the proposed review and approval arrangement meets your requirements.

### Public release history

On 27 December 2026 the [public releases API](https://api.github.com/repos/Dineth2006/grabit/releases)
listed six releases from v1.2.0 through v1.4.0, with 29 total Windows installer
downloads. These are asset download counts, not unique users. Refresh these
figures before applying. Link any public independent reviews or community
usage reports if available. The Foundation considers verifiable reputation
when assessing executable applications, and may defer a new project.

## Before submitting

- Publish the license, signing policy and workflow on master. Check the links
  above while signed out. Add the policy link to the existing GitHub release
  page as well. Future releases get this link from the workflow.
- Verify rights to license the original code and artwork. Review the component
  inventory against the [third-party notices](../THIRD_PARTY_NOTICES.md).
  Confirm no proprietary or commercially dual-licensed project components.
  Check historical tracked binaries separately before describing their origin.
- For each release, retain the exact corresponding source, patches, build scripts
  and license notices for bundled copyleft binaries. Arrange equivalent download
  access alongside the releases. In particular verify FFmpeg and its codecs,
  Qt/PySide and Qt WebEngine's Chromium notices, Mutagen and the AppImage runtime.
  Generic upstream homepages and wheel names alone do not fulfill this step.
- Verify GitHub MFA, restrict master and release tags to trusted maintainers,
  and review external changes before merging. Supply your own contact email
  in the form. Enable SignPath MFA upon enrollment. Do not send private keys.
- Submit only after reviewing the Foundation terms. Confirm sole-maintainer
  eligibility, the permitted build sources and the publisher subject with SignPath.

## After approval

1. Connect the official SignPath GitHub integration only to Dineth2006/grabit.
   Restrict the trusted build policy to GitHub-hosted runners, release.yml,
   protected release tags and approved master dry runs. Require manual approval
   for both requests. Never grant approval rights to the submitter token.
2. Create ZIP artifact configurations named **app** and **installer** using
   [app.xml](../packaging/signpath/app.xml) and [installer.xml](../packaging/signpath/installer.xml).
   Each receives a required version parameter. Review the exact commit,
   filename and matching version before approval. Do not broaden these rules to
   DLLs, arbitrary executables or the contents of third-party packages.
3. Configure GitHub Actions repository variables SIGNPATH_ORGANIZATION_ID,
   SIGNPATH_PROJECT_SLUG, SIGNPATH_POLICY_SLUG and SIGNPATH_PUBLISHER_SUBJECT
   (exact trusted signer certificate subject as Windows reports it, confirmed
   with the provider). Store SIGNPATH_API_TOKEN as an Actions secret, scoped to
   a submit-only identity. Keep the existing release manifest key separate.
4. Leave SIGNPATH_ENABLED unset. Run Release GrabIt manually on master with
   sign_windows checked. This builds without publishing. Approve the app,
   then the installer. The workflow requires a valid timestamped Windows
   signature and the expected publisher and file metadata. A test certificate
   outside the Windows trust chain will fail the production check.
5. Inspect both signatures and test installation on a clean Windows machine.
   Set SIGNPATH_ENABLED to true only after this passes. With the flag enabled,
   a failed submission, timeout or signature mismatch stops the tag release.
   Until then tag builds retain the original unsigned behavior. Do not push
   a release tag as a signing test.
6. Update the policy status and README when signing actually starts. Confirm
   the release notes link to the policy and the signed manifest covers the
   final installer bytes. Keep prior release assets unchanged.
