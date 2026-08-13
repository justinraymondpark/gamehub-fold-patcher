# Troubleshooting

Start by running `./build.sh --help` and confirming that the two input hashes
match [the supported values](../README.md#supported-inputs). Do not work around
an unsupported-input error by editing out hash checks.

## The build rejects the GameHub APK

Symptoms include `unsupported GameHub`, `SHA-256 mismatch`, or an anchor
validation failure.

1. Hash the file directly:

   ```bash
   sha256sum inputs/GameHub-6.1.1.apk
   ```

   On macOS, use `shasum -a 256`.
2. Confirm the SHA-256 is
   `664037e338bc84a815f1b84747fe1d647b96664604107413656291ea645a3fc1`.
3. Make sure the file is a complete base APK, not an `.apkm`, `.xapk`, split
   APK, backup, previously patched APK, or renamed newer release.
4. Reacquire a clean file from your own lawful source. Do not ask maintainers
   to send or host it.

A matching version label with a different hash is unsupported.

## The build rejects or cannot find the PC engine

The full build requires PC-engine `101-2` with SHA-256
`a46269a9d35f64c941c1299b41d74fc8f0d6f27e17eee4f35d62d71ca483978f`.

- The PC engine is a GameHub-managed plugin; it is not installed into GameHub
  by running `adb install pcengine-101-2.apk`.
- The patcher does not download proprietary components.
- A plugin obtained from a different GameHub release, region, mirror, or date
  may have a different identity and must not be forced through this patch.
- If you only want adaptive orientation, omit `--pcengine`; understand that the
  result will not contain the D-pad fix or engine persistence guard.

## Bootstrap download or checksum failure

- Confirm DNS/TLS access to the upstream Apktool release host.
- Check the system clock and certificate store.
- Remove only the incomplete dependency file named in the error, then rerun
  `./bootstrap.sh`.
- Do not download a similarly named JAR from a third-party mirror and do not
  update the pinned checksum merely to accept it.

If the upstream release was legitimately replaced, stop and open an issue so
maintainers can investigate the provenance change.

## Java or Android SDK errors

Confirm versions:

```bash
java -version
javac -version
python3 --version
adb version
```

The supported toolchain is JDK 17, Python 3.10+, Android SDK Platform 36, and
Build Tools 36.0.0. Ensure the Android SDK environment/path selected by the
build contains `aapt2`, `zipalign`, and `apksigner` from Build Tools 36.0.0.
Using the newest tool found anywhere on the machine can produce a different
result; select the supported SDK explicitly as described by `build.sh --help`.

On WSL, keep the repository and temporary work on the Linux filesystem when
possible. Building through `/mnt/c` is substantially slower and can expose
path/permission differences.

## Signing fails

- Verify the keystore path and alias with `keytool -list -keystore PATH`.
- Let the build prompt for passwords, or use only the environment variables
  documented by `./build.sh --help`.
- Do not pass passwords as command-line arguments; other local processes and
  shell history may expose them.
- Do not commit the keystore. Back it up separately and securely.

The signing certificate shown in build metadata is a public fingerprint, not
the private signing key.

## `INSTALL_FAILED_UPDATE_INCOMPATIBLE`

Android already has the same clone package signed by a different key. An
in-place update is possible only with the original signing key.

The default clone package is `com.xiaoji.egggame.portrait`; stock GameHub uses
a different package and is not the conflicting installation.

Your choices are:

- rebuild with the same keystore and alias used for the installed clone; or
- back up anything important, uninstall the clone, and install the new build.

Uninstalling the clone deletes its private app data. It does not uninstall
stock GameHub, but do not proceed until you are comfortable losing the clone's
settings, imported library state, saves stored only there, and downloaded
components.

## ADB shows no device or `unauthorized`

```bash
adb kill-server
adb start-server
adb devices
```

Unlock the phone, select a USB mode that permits data, accept the USB-debugging
fingerprint prompt, and try a known data-capable cable/port. Revoke old USB
debugging authorizations in Android developer settings if the prompt never
returns. Avoid posting `adb devices -l` output without redacting the serial.

## The clone installs but sign-in or integrations fail

The clone has a different package ID and a locally generated signing
certificate. OAuth redirects, social sign-in, push notifications, integrity
checks, and vendor services can be bound to the stock package/signature and may
reject the clone. This patcher cannot safely bypass those controls. Use only a
vendor-supported sign-in path that works, or keep using stock GameHub for the
affected feature.

The clone also starts with separate, empty app data. Stock GameHub's login,
library, and settings do not migrate automatically.

## The launcher is too short or tall

The portrait launcher defaults to 60% of available height. Rebuild with a
ratio from 0.50 through 1.00, for example:

```bash
./build.sh \
  --gamehub inputs/GameHub-6.1.1.apk \
  --pcengine inputs/pcengine-101-2.apk \
  --panel-ratio 0.70 \
  --keystore /path/to/release.jks \
  --key-alias gamehub-fold
```

This setting does not change the PC game's landscape aspect ratio.

## Portrait gameplay is centered, stretched, or still landscape

- Confirm you installed this repository's full build, not stock GameHub or an
  older clone.
- Force-stop the clone, reopen it, and test again after rotating/folding.
- Turn GameHub's in-game **Full Screen** option off if the framebuffer is
  stretched vertically.
- Disable per-app orientation overrides, forced aspect-ratio settings, or
  Samsung Labs settings for the clone while testing; record them before
  changing them.
- Record the cover and inner display dimensions reported by Android and whether
  the failure happens after a live fold/unfold or on a clean activity launch.

Expected behavior is top-aligned aspect-fit gameplay on the portrait cover
display, and normal full-area behavior on the unfolded display or in landscape.

## The inner display retains the cover-screen layout

First cold-launch the clone while unfolded. If that works, reproduce the issue
by folding/unfolding while the launcher or game is active and report the exact
sequence. Include Android/One UI version, display dimensions, and whether the
activity was recreated. Do not post a full bugreport; provide a short redacted
log excerpt if requested.

## D-pad holds pause again

The fixed behavior is immediate movement that continues for the entire hold,
followed by immediate release. Analog-stick behavior should be unchanged.

Check the following:

1. The build used `--pcengine` and its metadata says the D-pad/persistence
   feature is enabled.
2. You launched the patched clone, not stock GameHub.
3. You cold-started the clone after installation.
4. The output APK checksum matches `dist/SHA256SUMS`.
5. The issue affects the physical D-pad rather than an Android key-repeat or
   accessibility feature in another app.

GameHub may display “downloading and installing required components” for
legitimate first-run setup. In a healthy full build, however, an optional
engine refresh must not replace the verified patched engine. If the pause
returns after that message, stop testing and report:

- `build-metadata.json`;
- output APK SHA-256;
- whether it worked before the component message;
- controller make/model and whether Android exposes the D-pad as keys, a HAT
  axis, or both, if known;
- a short, redacted log covering cold launch and one game launch.

Do not publish the PC-engine file, installed app-private files, or unredacted
logcat. Do not manually overwrite GameHub's private plugin files.

## A game no longer launches after patching

Test the same game in stock GameHub without changing its data. If only the
clone fails:

- verify both supported input hashes and build metadata;
- let required first-run components finish;
- check free storage and network access;
- cold-start once after setup;
- capture only the shortest relevant, redacted error excerpt.

Installing the internal PC-engine APK separately will not repair the clone.
Avoid clearing app data until diagnostics are collected because it destroys
useful state and forces component setup again.

## Opening a useful issue

Include:

- host OS and versions of Bash, Python, JDK, Android SDK, and Build Tools;
- phone model, Android/One UI version, folded/unfolded state, and orientation;
- input hashes and `build-metadata.json`;
- panel ratio and whether the full or orientation-only variant was built;
- controller model and concise reproduction steps;
- exact error text and a minimal redacted log excerpt.

Do not include vendor APKs, output APKs, decompiled files, game files,
keystores/passwords, device serials, account identifiers, tokens, or full
bugreports. Use [../SECURITY.md](../SECURITY.md) instead of a public issue when
the report involves a vulnerability or exposed secret.
