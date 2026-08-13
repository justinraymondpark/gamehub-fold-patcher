# Privacy and local-data boundaries

GameHub Fold Patcher is designed as a local, source-only build tool. The
patcher itself does not require an account, send build analytics, upload input
files, or collect device data.

This statement covers the patcher, not the upstream GameHub application.
The rebuilt clone contains vendor code and retains its upstream network,
account, telemetry, and service behavior. Consult the vendor's privacy terms
before signing in or using online features.

## What a normal build reads

- the exact GameHub APK path supplied with `--gamehub`;
- the exact PC-engine APK supplied with `--pcengine`, for a full build;
- patcher source, pinned open-source tools, and Android build tools;
- the specified signing keystore during the signing step.

Input APKs are validated before patching. They should be pristine application
packages, not Android backups or archives containing app data.

`bootstrap.sh` makes a network request only to download its declared
open-source dependency and validates that dependency with a pinned digest.
The build should need no network access once bootstrap is complete. GameHub
itself may use the network when the resulting app runs.

## Local outputs

A successful build writes the signed APK, `SHA256SUMS`, and
`build-metadata.json` under `dist/`, plus disposable work/cache files. Build
metadata may include:

- input and output SHA-256 hashes;
- supported upstream versions and patch revision;
- panel ratio and selected feature variant;
- tool versions;
- the public fingerprint of the signing certificate.

It must not include passwords, private-key material, authentication tokens,
device serial numbers, account IDs, absolute input/keystore paths, home-folder
names, or environment-variable values. Review the metadata before sharing it.

Android exposes an APK's signing certificate publicly. When creating a local
key, use the generic `-dname` from the README rather than a real name or email.
The certificate does not contain the private key.

An APK built from pristine inputs does not contain the accounts, saves,
library, settings, or tokens from your installed GameHub app. Android stores
those separately in private app data. Do not use a backup archive as an input,
and do not add device files to the build tree.

## Separate app data on Android

The patched clone uses a separate package identity from stock GameHub. Android
therefore gives it a separate private-data area. Installing the clone does not
copy data from or modify stock GameHub. Signing in, configuring games, and
downloading components inside the clone will create new private data on the
device.

Uninstalling the clone normally deletes its private app data. Replacing it with
`adb install -r` preserves data only when Android sees the same package and
signing certificate. Back up anything important before uninstalling or changing
keys.

## Files that must never be committed

- GameHub, PC-engine, patched, aligned, or signed APKs;
- decoded/decompiled vendor trees or extracted vendor resources;
- keystores, private keys, password files, or signing environment dumps;
- `inputs/`, `dist/`, work directories, and tool caches;
- ADB backups, application data, saves, game files, controller profiles;
- logcat captures, bugreport ZIPs, screenshots, or screen recordings unless
  they have been deliberately reviewed and redacted.

Repository ignore rules are a guardrail, not a guarantee. Before any commit,
inspect both tracked and untracked changes. If a secret was committed, removing
the latest file is not sufficient: treat the key/token as compromised, rotate
it, and clean repository history with appropriate maintainer coordination.

## Diagnostics can be sensitive

ADB output, logcat, Android bugreports, screenshots, and shell transcripts can
contain device serials, local paths, usernames, account identifiers, game
library names, URLs, cookies, tokens, notifications, or content from other
apps.

When requesting help:

- prefer `build-metadata.json`, hashes, and short error excerpts;
- replace usernames, paths, serials, IDs, URLs, and tokens with clear redaction
  markers;
- do not publish a whole bugreport or unrestricted logcat;
- never attach an input/output APK or keystore to a public issue.

Security-sensitive material should be sent only through the private process in
[../SECURITY.md](../SECURITY.md).

## Sharing the project

Share a link to this source repository, not your locally built APK or input
files. A locally built APK generally contains a public signing certificate but
not the private key; nevertheless, distributing it may implicate vendor rights
or terms and is outside this project's source-only model.

See [../NOTICE.md](../NOTICE.md) for proprietary-software and affiliation
boundaries.
