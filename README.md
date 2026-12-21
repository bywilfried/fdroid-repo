# by Wilfried Apps — F-Droid repository

A single GitHub Actions workflow tracks official, published GitHub releases (no draft, prerelease, debug or nightly APKs):

| Application | GitHub |
|---|---|
| Prime Launcher | [Prime-launcher](https://github.com/bywilfried/Prime-launcher/releases) |
| Horloge Android | [Horloge-Android](https://github.com/bywilfried/Horloge-Android/releases) |
| NotiFlow | [NotiFlow](https://github.com/bywilfried/NotiFlow/releases) |
| Spliit Cloud Companion | [Spliit-Cloud-Companion](https://github.com/bywilfried/Spliit-Cloud-Companion/releases) |

## How it works

The workflow selects the latest official release via GitHub's releases API, downloads the APK temporarily, checks its size/digest, signature and Android package, then uses fdroidserver to generate signed indexes. Netlify hosts **only** the static catalogue, icons, and explicit HTTP 302 redirects to the original GitHub release assets. No duplicated APKs are deployed. Launcher icons are synchronized from explicit Android resource paths in the latest official release tag (configured in `apps.json`), not potentially outdated Fastlane icons. Phone screenshots and other store graphics are synchronized from each application's public `main` branch (Fastlane / metadata directories). All graphics are included in the signed index and checked after deployment. Changes to image Git blob hashes trigger a catalogue refresh even without a new APK release. Spliit Cloud Companion has no screenshots until they are provided. Horloge Android uses the dedicated `fdroid/metadata/android/en-US/images/phoneScreenshots/` directory in its application repository to avoid distributing inherited upstream screenshots; until fork-specific images are uploaded, no screenshots are published for Horloge.

All available official GitHub releases with the same package ID and signing certificate as the latest release are indexed; older APKs with different identifiers, signatures, debug builds or duplicate version codes are omitted and logged. The metadata uses the common publisher name `by Wilfried` to group related apps. Package IDs and signing certificates are checked against the previously published manifest before replacing it. The first run trusts the official GitHub owner and lists the verified fingerprints; optionally pin each known certificate with `signer_sha256` in the matching rule in `apps.json`. Prime's published Release and Stable assets have separate package IDs: switching between them requires intentional migration after initial deployment, not a transparent Android update.

## One-time setup

1. Create a **dedicated** Netlify site (do not reuse your main website: the workflow replaces its published files). Set its domain, e.g. `fdroid.bywilfried.fr`, or use its default `*.netlify.app` domain. Make sure HTTPS works.
2. Link the dedicated Netlify project to `bywilfried/fdroid-repo` with production branch `netlify`, no build command, and publish directory `.` (repository root). The branch contains only the generated public site, plus a minimal `netlify.toml`. The canonical URL defaults to `https://bywilfried-fdroid.netlify.app/fdroid/repo`; before distributing it you may override `FDROID_REPO_URL` in [GitHub Actions variables](https://github.com/bywilfried/fdroid-repo/settings/variables/actions). No Netlify personal access token is required.
3. Generate a **new, separate repository signing key** on a trusted device with Java installed. Do not reuse any app signing key. Use a strong password and enter the same password for the key and keystore:

   ```bash
   keytool -genkeypair -storetype JKS -keystore repo.jks -alias fdroidrepo -keyalg RSA -keysize 4096 -validity 10000 -dname "CN=by Wilfried Apps"
   base64 -w0 repo.jks
   ```

   On Windows PowerShell, get the Base64 value with:

   ```powershell
   [Convert]::ToBase64String([IO.File]::ReadAllBytes((Resolve-Path .\repo.jks)))
   ```

   Keep an encrypted backup of the JKS file and password; losing it means clients cannot trust future updates. Never commit the key, Base64 value, or password.

4. In [GitHub Actions secrets](https://github.com/bywilfried/fdroid-repo/settings/secrets/actions) create:
   - `FDROID_KEYSTORE_BASE64`: the single-line Base64 value from step 3.
   - `FDROID_KEYSTORE_PASSWORD`: the chosen password.
   - Optional only if the Git integration does not trigger deploys: `NETLIFY_BUILD_HOOK`, the unique build hook URL of the dedicated project targeting branch `netlify`. Treat the URL as sensitive; do not use a personal access token.
5. In [Actions](https://github.com/bywilfried/fdroid-repo/actions), run **Synchronize official releases** with `publish` unchecked. Without signing secrets it performs APK verification only; with both signing secrets it builds a downloadable signed catalogue artifact without publishing anything. Check the logs and signing fingerprints.
6. Run again with `publish` checked to push the signed site to the `netlify` branch and verify the site after Netlify deploys; Hourly scheduled publication is enabled by default (at minute 00); set the GitHub Actions repository variable `FDROID_AUTO_PUBLISH` to `false` only if you want to pause it. Change detection skips deployment when the published manifest is unchanged, avoiding unnecessary Netlify deploys.

The published page contains the repository URL including its signing fingerprint. Users should add this URL to F-Droid. Verify the repository fingerprint before sharing it, e.g. with `keytool -list -v -keystore repo.jks -alias fdroidrepo`. Test adding the repository and installing/updating an app in F-Droid and Droid-ify on a device: HTTP redirects are not yet verified with every Android client. If a client cannot follow redirects, a conventional APK mirror may be needed.

No changes are required in the four application repositories. Modify `apps.json` to add new apps or adjust official asset patterns. A signed static site artifact is available when the signing secrets and URL are set; it may also be deployed manually to Netlify.

## Safety

Do not print secrets in logs. Changing the signing key or canonical URL after distribution is a migration, not a regular update. A mismatch or replaced APK with an unchanged version code stops the workflow instead of publishing inconsistent metadata.
