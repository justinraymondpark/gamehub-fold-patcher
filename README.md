# GameHub Fold Patcher

GameHub Fold Patcher is an unofficial, source-only tool that creates a
side-by-side GameHub build with foldable-friendly layouts and a controller
D-pad fix. You provide the supported GameHub and PC-engine APKs from copies
you are entitled to use; the repository does not contain or download either
vendor APK.

The current patch targets one exact upstream combination. Hash checks are a
safety feature: do not disable them to force a different release through the
patcher.

## What the patch changes

- On a closed foldable in portrait, GameHub's launcher occupies the upper
  60% of the display by default. The ratio is configurable from 0.50 to 1.00.
- PC gameplay keeps its landscape aspect ratio and is aligned to the top of a
  portrait cover display, leaving the lower area available for a controller.
- On the inner display, or when the phone is rotated to landscape, GameHub
  returns to the normal full-area layout.
- PC-engine `101-2` no longer inserts a pause after the first physical D-pad
  press. Taps, holds, and releases are delivered without the faulty delayed
  up/down sequence; analog-stick handling is unchanged.
- The patched clone repairs the known `101-2` engine from its verified
  embedded copy at startup. While that engine is healthy, it skips GameHub's
  optional engine checksum refresh so the vendor copy cannot silently replace
  the fix. Missing or corrupt engine state can still enter GameHub's normal
  required-component bootstrap path.

This project does not add games, bypass authentication or licensing, or alter
GameHub's online services.

## Supported inputs

| Input | Required identity |
| --- | --- |
| GameHub | Version `6.1.1`; SHA-256 `664037e338bc84a815f1b84747fe1d647b96664604107413656291ea645a3fc1`; MD5 `bdbf223c9f36bbd862fa39c6a2841a60` |
| PC engine | Package `com.xiaoji.egggame.plugin.pcengine`; version `101-2` (version code 101, schema 2); SHA-256 `a46269a9d35f64c941c1299b41d74fc8f0d6f27e17eee4f35d62d71ca483978f` |

Filenames do not establish identity; the build verifies file contents. The
MD5 is retained only as a convenient identifier for the known GameHub file.
SHA-256 is the authoritative check.

The PC engine is a GameHub-managed component, not a standalone app. Installing
its APK with `adb install` will not patch GameHub. The patcher needs the exact
APK file as build input and will not retrieve it for you. Obtain both inputs
from your own lawful sources; please do not post download links or vendor files
in issues, pull requests, or Discussions.

## Requirements

- macOS, Linux, or WSL with Bash 3.2 or newer
- Python 3.10 or newer
- JDK 17 (`java`, `javac`, and `keytool` on `PATH`)
- Android SDK Platform 36 and Build Tools 36.0.0
- `adb` for device installation (not required merely to build)
- Several gigabytes of free temporary disk space

The bootstrap script downloads Apktool 2.12.1 from its upstream release and
verifies a pinned digest before using it. A mismatched download is rejected.
No GameHub component is fetched by bootstrap or build.

## Build

Clone this repository and bootstrap its open-source tooling:

```bash
git clone https://github.com/justinraymondpark/gamehub-fold-patcher.git
cd gamehub-fold-patcher
./bootstrap.sh
mkdir -p inputs
```

Copy your two supported input files into `inputs/`, then verify them yourself:

```bash
sha256sum inputs/GameHub-6.1.1.apk inputs/pcengine-101-2.apk
```

On macOS, use `shasum -a 256` if `sha256sum` is unavailable.

Create a dedicated signing key once. Do not reuse an app-store, employer, or
unrelated Android release key:

```bash
mkdir -p "$HOME/.config/gamehub-fold-patcher"
keytool -genkeypair \
  -keystore "$HOME/.config/gamehub-fold-patcher/release.jks" \
  -alias gamehub-fold \
  -keyalg RSA -keysize 3072 -validity 10000 \
  -dname "CN=GameHub Fold Local Key, O=Local"
```

The generic distinguished name avoids placing your real name in the public
signing certificate embedded in each APK. The private key itself is never
placed in an APK.

Build the full portrait and D-pad variant:

```bash
./build.sh \
  --gamehub inputs/GameHub-6.1.1.apk \
  --pcengine inputs/pcengine-101-2.apk \
  --keystore "$HOME/.config/gamehub-fold-patcher/release.jks" \
  --key-alias gamehub-fold
```

The build prompts for signing passwords. For unattended local builds, use the
password environment variables documented by `./build.sh --help`; never put a
password on the command line, in a config file committed to Git, or in shell
history.

The default launcher height can be changed at build time:

```bash
./build.sh \
  --gamehub inputs/GameHub-6.1.1.apk \
  --pcengine inputs/pcengine-101-2.apk \
  --panel-ratio 0.70 \
  --keystore "$HOME/.config/gamehub-fold-patcher/release.jks" \
  --key-alias gamehub-fold
```

`--panel-ratio` accepts `0.50` through `1.00` and affects only the launcher on
a portrait display. PC gameplay remains top-aligned and aspect-fit.

To create an orientation-only build, omit `--pcengine`. That build does not
contain the D-pad fix, engine self-repair, or manual engine-update guard:

```bash
./build.sh \
  --gamehub inputs/GameHub-6.1.1.apk \
  --keystore "$HOME/.config/gamehub-fold-patcher/release.jks" \
  --key-alias gamehub-fold
```

Successful full builds produce:

```text
dist/GameHub-6.1.1-Fold-r1.apk
dist/SHA256SUMS
dist/build-metadata.json
```

Review `build-metadata.json` and verify the checksum before installing. It
records reproducibility information, not signing passwords or absolute local
paths.

The default revision is `r1`. Whenever you make a behavior/configuration
change that should update an existing clone, pass a higher
`--patch-revision N`; this monotonically raises the APK version code and keeps
outputs distinguishable.

## Install and update your clone

Enable USB debugging, connect the phone, and confirm that ADB sees it:

```bash
adb devices
adb install -r dist/GameHub-6.1.1-Fold-r1.apk
```

The patched package uses clone ID `com.xiaoji.egggame.portrait` and installs
beside stock GameHub with separate app data. It
does not read, migrate, update, or remove the stock installation. The clone
therefore needs its own sign-in, settings, component setup, and game imports.
Some third-party sign-in or push providers may reject a cloned package or a
locally generated signing certificate.

On a fresh clone, let GameHub finish its first required-component download,
then fully close and reopen the clone once. The startup helper can apply the
D-pad fix only after PC-engine `101-2` exists in GameHub's private storage.

Keep secure backups of the keystore, alias, and passwords. Every future build
installed over this clone must use the same package name and signing key.
Losing the key means Android cannot update the installed clone in place.

On a portrait cover display, leave GameHub's in-game **Full Screen** option off
if enabling it stretches the landscape framebuffer vertically.

Cover-screen landscape follows Android's normal rotation policy. Enable system
auto-rotate (or manually allow landscape) if a compact cover display remains
portrait while you turn the phone.

## Upstream updates are manual

Do not run a newly released GameHub or PC engine through the old patches. The
current build intentionally prevents optional replacement of a healthy patched
engine. This preserves controller behavior, but it also means future engine
features and fixes are not adopted automatically.

Wait for the source patcher to add the exact new hashes, rebuild with your own
new inputs, and sign with the same key. Maintainers and contributors should
follow [docs/UPDATING.md](docs/UPDATING.md); ordinary users can follow its
"For builders" section.

## Repository contents

This source repository is intended to contain only:

- original build and validation scripts;
- narrowly scoped patch descriptions or binary deltas;
- original helper source used by the patch;
- tests, documentation, and pinned metadata for supported versions.

It must not contain GameHub or PC-engine APKs, decompiled vendor trees,
extracted vendor resources, patched APKs, keystores, passwords, device backups,
logs, saves, account data, or other user files. See [docs/PRIVACY.md](docs/PRIVACY.md)
before sharing diagnostics or a fork.

## Help and project boundaries

Start with [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md). When opening an
issue, include tool versions, input hashes, `build-metadata.json`, the failed
step, and a short redacted log. Do not attach either input APK, an output APK,
a keystore, or unreviewed device logs.

For security-sensitive reports, follow [SECURITY.md](SECURITY.md). For
affiliation, redistribution, trademark, and warranty terms, read
[NOTICE.md](NOTICE.md). Contributions must follow
[CONTRIBUTING.md](CONTRIBUTING.md), and locally required tools are summarized
in [THIRD_PARTY.md](THIRD_PARTY.md).

## Unofficial project

This is an independent community project. It is not affiliated with, endorsed
by, sponsored by, or supported by GameHub or its developer/publisher, GameSir,
Samsung, Valve/Steam, RetroArch, or any other vendor mentioned in the docs.
Product names and trademarks belong to their respective owners.

The repository does not grant a license to proprietary input files or rebuilt
outputs. You are responsible for obtaining inputs lawfully and for complying
with licenses, terms of service, and laws that apply to you.
