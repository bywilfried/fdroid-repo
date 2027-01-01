# by Wilfried Apps — F-Droid repository

A personal F-Droid repository for open-source Android applications maintained by [by Wilfried](https://github.com/bywilfried).

Install and update official releases from a single catalogue, without having to check each project's GitHub releases separately.

[![Add F-Droid / Neo Store repository](https://img.shields.io/badge/F--Droid%20%2F%20Neo%20Store-Add%20repository-287b45)](https://fdroid.link/#https://bywilfried-fdroid.netlify.app/fdroid/repo?fingerprint=45856715E3E255BF1C2347FD9AE9C6E660208785635F514634787F944B843C1F)
[![Browse catalogue](https://img.shields.io/badge/Catalogue-Browse%20apps-287b45)](https://bywilfried-fdroid.netlify.app/)
[![Synchronization](https://github.com/bywilfried/fdroid-repo/actions/workflows/sync.yml/badge.svg)](https://github.com/bywilfried/fdroid-repo/actions/workflows/sync.yml)

## Installation

1. Install an F-Droid-compatible client, such as [F-Droid](https://f-droid.org/), [Neo Store](https://github.com/NeoApplications/Neo-Store) or [Droid-ify](https://github.com/Droid-ify/client).
2. On your Android device, use the **Add repository** link above or visit the [catalogue](https://bywilfried-fdroid.netlify.app/).
3. Confirm the repository addition, enable it if your client leaves it disabled, and refresh the catalogue.

Alternatively, add the following repository URL manually:

```text
https://bywilfried-fdroid.netlify.app/fdroid/repo?fingerprint=45856715E3E255BF1C2347FD9AE9C6E660208785635F514634787F944B843C1F
```

**Repository signing certificate — SHA-256:**

```text
45856715E3E255BF1C2347FD9AE9C6E660208785635F514634787F944B843C1F
```

Verify this fingerprint when adding the repository. It identifies the catalogue signing certificate, not the individual APK signing certificates.

## Available applications

| Application | Description | GitHub |
|---|---|---|
| **Prime Launcher** | Customizable Android launcher | [Source](https://github.com/bywilfried/Prime-launcher) · [Latest release](https://github.com/bywilfried/Prime-launcher/releases/latest) · [All releases](https://github.com/bywilfried/Prime-launcher/releases) |
| **Clock for Android (Horloge Android)** | Clock, alarms, timers and stopwatch | [Source](https://github.com/bywilfried/Horloge-Android) · [Latest release](https://github.com/bywilfried/Horloge-Android/releases/latest) · [All releases](https://github.com/bywilfried/Horloge-Android/releases) |
| **NotiFlow** | Manage and filter notifications | [Source](https://github.com/bywilfried/NotiFlow) · [Latest release](https://github.com/bywilfried/NotiFlow/releases/latest) · [All releases](https://github.com/bywilfried/NotiFlow/releases) |
| **Spliit Cloud Companion** | Android companion for Spliit Cloud | [Source](https://github.com/bywilfried/Spliit-Cloud-Companion) · [Latest release](https://github.com/bywilfried/Spliit-Cloud-Companion/releases/latest) · [All releases](https://github.com/bywilfried/Spliit-Cloud-Companion/releases) |
| **Tasks** | Organize tasks, reminders, lists and tags | [Source](https://github.com/bywilfried/My-tasks) · [Latest release](https://github.com/bywilfried/My-tasks/releases/latest) · [All releases](https://github.com/bywilfried/My-tasks/releases) |

The latest indexed versions are shown in the [live catalogue](https://bywilfried-fdroid.netlify.app/). The GitHub release links may show a newer version before the next successful catalogue synchronization.

### About the projects

These applications are maintained to address personal needs and shared with the open-source community. Some are forks that add features or customization outside the scope of their upstream projects. See each project's README for its origins, features, license and contribution information.

## Updates and distribution

- The catalogue follows the latest published, non-draft, non-prerelease GitHub release of each configured project.
- APK selection is based on the actual Android package ID, not on a specific APK filename or version naming convention. Debuggable APKs and identifiable development or prerelease version names are excluded. The latest release must contain exactly one matching production APK.
- Compatible historical releases are included when they have the same package ID and signing certificates as the latest release and a distinct, older version code.
- Version publication dates come from the original GitHub release's `published_at` timestamp, rather than the date the APK was downloaded or the catalogue regenerated.
- The [synchronization workflow](https://github.com/bywilfried/fdroid-repo/actions/workflows/sync.yml) is scheduled hourly at minute **20 (UTC)**. GitHub Actions may delay scheduled runs, so updates are not guaranteed at an exact time.
- Launcher icons are taken from the configured Android resource paths in the published release tags; screenshots and other configured store graphics are synchronized from each application's public `main` branch. Graphics changes can trigger a catalogue refresh without a new APK release. Screenshots are omitted when not supplied.

The catalogue is generated by fdroidserver and signed using a dedicated repository key. Netlify hosts the indexes, graphics and HTTP 302 redirects; the APKs themselves are downloaded directly from the original GitHub release assets. No duplicate APKs are deployed to Netlify.

## Security and integrity

The synchronization checks APK size, available GitHub SHA-256 digests, package identity, version codes and APK signatures. Once a catalogue has been published, subsequent updates must retain the same package IDs and signing certificates. Replacing an APK without changing its version code, downgrading the latest version or unexpectedly changing package identity/signature stops publication.

The generated indexes are checked against the verified APKs, release dates and store metadata. The deployment workflow also verifies the published catalogue and download redirects.

- [Published catalogue manifest](https://github.com/bywilfried/fdroid-repo/blob/netlify/fdroid/repo/catalog-manifest.json) — indexed versions, package IDs, APK hashes, signing fingerprints and original release URLs.
- [Synchronization history](https://github.com/bywilfried/fdroid-repo/actions/workflows/sync.yml) — public workflow runs and verification logs.
- [Application configuration](apps.json) — allowed package IDs, optional signer pins, metadata and graphics sources.

This is an independent third-party repository, not the official F-Droid repository. It distributes developer-published builds rather than rebuilding the applications from source. Client support for redirected APK downloads may vary.

## Support and feedback

- For an application-specific bug or feature request, use the corresponding project's GitHub issue tracker.
- For catalogue, synchronization or download problems, [open an issue in this repository](https://github.com/bywilfried/fdroid-repo/issues).
- [☕ Support development](https://buymeacoffee.com/bywilfried).

## Maintainer documentation

<details>
<summary>Deployment and initial setup</summary>

### Architecture

The `main` branch contains the application configuration, scripts and workflow. The `netlify` branch contains only the generated public catalogue and a minimal Netlify configuration.

### One-time setup

1. Create a **dedicated** Netlify site with HTTPS enabled. Do not reuse your main website: publication replaces its deployed files.
2. Connect the Netlify site to this GitHub repository, with production branch `netlify`, no build command and publish directory `.`. The default canonical URL is `https://bywilfried-fdroid.netlify.app/fdroid/repo`. Set the repository variable `FDROID_REPO_URL` before distribution if using a different HTTPS host with the `/fdroid/repo` path. No Netlify personal access token is required.
3. On a trusted device with Java, generate a **separate repository signing key**. Do not reuse an application signing key. Use a strong password and the same password for the key and keystore:

   ```bash
   keytool -genkeypair -storetype JKS -keystore repo.jks -alias fdroidrepo -keyalg RSA -keysize 4096 -validity 10000 -dname "CN=by Wilfried Apps"
   base64 -w0 repo.jks
   ```

   On Windows PowerShell:

   ```powershell
   [Convert]::ToBase64String([IO.File]::ReadAllBytes((Resolve-Path .\repo.jks)))
   ```

   Keep an encrypted backup of the keystore and password. Never commit the keystore, Base64 value or password.

4. In [GitHub Actions secrets](https://github.com/bywilfried/fdroid-repo/settings/secrets/actions), configure:
   - `FDROID_KEYSTORE_BASE64`: single-line Base64 keystore.
   - `FDROID_KEYSTORE_PASSWORD`: keystore and key password.
   - Optional `NETLIFY_BUILD_HOOK`: sensitive, project-specific build hook URL targeting the `netlify` branch, only if Git integration does not trigger deployment.
5. Run [Synchronize official releases](https://github.com/bywilfried/fdroid-repo/actions/workflows/sync.yml) with `publish` unchecked and `force` checked for an initial validation. Without signing secrets, the workflow verifies the APKs only. With signing secrets, it creates a signed static catalogue artifact.
6. Run the workflow with `publish` checked to publish to the `netlify` branch and verify the deployment. Compare the published repository fingerprint with the output of:

   ```bash
   keytool -list -v -keystore repo.jks -alias fdroidrepo
   ```

7. Test repository addition, installation and updates in the intended clients before sharing the URL.

### Routine maintenance

- Scheduled runs automatically publish changes unless the repository variable `FDROID_AUTO_PUBLISH` is set to `false`.
- Changes to `apps.json`, `scripts/**` or the synchronization workflow trigger validation on `main`. These push-triggered runs do not deploy the site; scheduled runs or explicit manual publication do.
- Use `publish` to deploy manually. Use `force` to rebuild even when the source manifest is unchanged. Otherwise unchanged catalogues are skipped.
- Add apps or modify package rules in `apps.json`. Legacy asset-pattern fields do not determine APK selection. Optional `signer_sha256` rules pin APK signing certificates.
- Ensure each project publishes exactly one matching production APK in its latest official release. Filenames can change without requiring catalogue changes.
- Prime Launcher Release and Stable APKs have different package IDs; switching between them requires intentional migration.
- Keep fork-specific images in the configured store graphics directories to avoid publishing inherited upstream screenshots.
- Signed catalogue artifacts contain no APKs or signing keys and may also be deployed manually.
- Changing the repository signing key or canonical URL after distribution is a migration, not a routine update. Never expose signing secrets in logs.

</details>
