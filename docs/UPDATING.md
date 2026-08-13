# Updating for a new GameHub or PC-engine release

The patcher is version-pinned by design. A new upstream version is unsupported
until its behavior and exact bytes have been reviewed. Updating a hash alone is
not enough: offsets, classes, resources, lifecycle behavior, plugin identity,
and update logic can all change between releases.

## For builders

If GameHub announces or downloads an update:

1. Keep your working patched clone and its signing key. Do not uninstall it
   merely because a new upstream version exists.
2. Do not disable input verification or substitute the new file under an old
   filename. A hash rejection is the intended result.
3. Obtain the new GameHub and, when applicable, PC-engine APK from copies you
   are entitled to use.
4. Check this repository for a release that explicitly lists both of your
   SHA-256 hashes.
5. Once supported, rebuild from clean inputs and sign with the same keystore
   and alias used for your installed clone.
6. Read the release notes. If the new host requires a different clone package
   or signing lineage, it cannot be installed as an in-place update.
7. Install with `adb install -r`, then run the fold/orientation/controller
   smoke tests below before deleting your previously working output.

The healthy-engine update guard means the patched clone may remain on its
known engine even when GameHub offers a newer optional component. That is
intentional. Do not manually copy an unknown engine into the clone's private
files and do not install the PC-engine APK with `adb`; it is an internal
GameHub component, not a standalone application.

## Maintainer workflow

The goal is to port each *behavioral change*, not replay old offsets against
new bytes. Work only from personally supplied upstream files and keep decoded
trees, APKs, logs, and keys outside Git.

### 1. Record provenance before decoding

For each input, record:

- filename used locally;
- SHA-256 (and any upstream-published digest);
- APK package ID, version name, and version code;
- signing-certificate SHA-256;
- PC-engine schema/plugin identity, when applicable;
- source and acquisition date in private maintainer notes.

Useful read-only commands include:

```bash
sha256sum GameHub-new.apk pcengine-new.apk
apksigner verify --print-certs GameHub-new.apk
apksigner verify --print-certs pcengine-new.apk
aapt2 dump badging GameHub-new.apk
aapt2 dump badging pcengine-new.apk
```

On macOS, `shasum -a 256` can replace `sha256sum`. Never treat a filename or
version string as sufficient identity.

Compare the new signatures and package identities with the prior supported
release. An unexpected signer is a stop condition, not something to patch
around.

### 2. Start with clean, disposable decode directories

- Decode the prior supported input and the new input with the same pinned
  Apktool version.
- Keep framework caches and decode output out of the repository.
- Generate focused diffs. Do not commit whole decompiled trees, vendor
  resources, or reconstructed source.
- Re-identify code semantically using call flow, types, constants, resource
  roles, and runtime traces. Obfuscated class names and instruction offsets are
  not stable identifiers.

Every patch operation should have a narrow precondition and fail closed when
its expected anchor is absent or appears more than once.

### 3. Re-port the adaptive host layout

Verify each part independently:

1. The clone package and every package-scoped provider authority, permission,
   manifest reference, and intent target remain internally consistent.
2. The launcher constraint is based on current window geometry/orientation,
   not a hard-coded device model. In portrait it uses the configured panel
   ratio and stays at the top.
3. PC gameplay presents an upright portrait activity on the cover display,
   while its landscape guest surface remains aspect-fit and top-aligned.
4. Landscape cover-screen use and the unfolded inner display use the full
   available area.
5. Configuration changes are recalculated on rotate, fold, unfold, resume, and
   activity recreation. A cover-display measurement must not be cached and
   reused after unfolding.
6. System bars and cutouts do not unintentionally cover controls. Confirm the
   title/status/navigation-bar behavior on a physical device.

Do not merely force a manifest orientation globally; that reproduces the
letterboxing and stale-size problems this project is intended to solve.

### 4. Audit the PC-engine D-pad path before patching it

Engine `101-2` exhibited this sequence for a physical direction hold:

```text
initial press -> immediate XInput DOWN
25 ms later  -> forced XInput UP
350 ms later -> second XInput DOWN
release      -> immediate final XInput UP
```

That caused a nudge, pause, then movement. Analog input bypassed the faulty
path. The supported `101-2` patch returns after the immediate DOWN and before
either delayed callback is scheduled, while preserving the existing release
path.

For a new engine:

1. Test it unmodified first. The vendor may already have fixed the regression.
2. Trace key events and HAT-axis events. Controllers may report a D-pad as
   keys, an `ABS_HAT` motion axis, or both.
3. Locate the new semantic equivalent of immediate press, delayed forced
   release, delayed repeat, source tracking, and final release.
4. If no regression exists, do not carry the old binary edit forward.
5. If it remains, make the smallest patch that removes the bad delayed
   sequence while retaining taps, holds, diagonals, multi-source handling, and
   immediate release.
6. Pin the patch to the entire input APK hash plus exact local instruction
   anchors. Recompute DEX header checksum/signature fields when changing DEX
   bytes, then align and sign the plugin artifact used inside the host.

Never apply the old `classes.dex` offset to a new engine just because nearby
bytes happen to match.

### 5. Update engine persistence as one atomic change

The full build has two coupled mechanisms:

- a startup helper that recognizes only approved official/patched identities,
  verifies the embedded engine, and atomically repairs GameHub's durable and
  active engine copies; and
- a launch-strategy guard that bypasses optional remote replacement only when
  the engine state is already `Ready`.

For every supported engine update, review and update all of the following:

- plugin package ID, version code/name, and schema;
- official input SHA-256;
- locally patched plugin SHA-256 and signer certificate digest;
- embedded asset name and digest;
- durable and active identity-record expectations;
- any exact host code anchors used by the `Ready` guard.

The helper must reject an unknown version or hash. It must never downgrade a
newer engine to `101-2`, accept a partially matched identity, overwrite an
unrelated plugin, or update the identity record before both APK moves succeed.

Confirm that `NotReady`, missing, and corrupt states can still reach the
required-component bootstrap. Confirm separately that a healthy patched
engine does not make the optional `/plugin/latest` request or get replaced on
game launch. A successful engine handshake alone is insufficient; compare the
active engine SHA-256 after first launch and after a second cold launch.

### 6. Bump patch identity and update documentation

- Increase the clone version code and patch revision.
- Use an unambiguous version name and output filename.
- Add the new supported input hashes and expected output metadata.
- Keep old version entries only when they remain tested and buildable.
- Update D-pad technical notes if the patch semantics changed.
- Document migrations, removed features, login/data compatibility, and any
  required clean install.

Run the build twice from fresh work directories and investigate unexplained
differences. Expected signing nondeterminism, if any, should be documented;
patch content and embedded engine hashes must still match their pinned values.

### 7. Test on hardware

At minimum, test this matrix before declaring support:

| State | Expected result |
| --- | --- |
| Cover screen, portrait, launcher | Top panel at default 0.60 and at one non-default ratio |
| Cover screen, portrait, PC game | Upright activity; landscape guest aspect-fit at top; no stretch |
| Cover screen, landscape | Normal full-area launcher and gameplay |
| Inner display, portrait and landscape | Normal full-area layout |
| Fold/unfold and rotate while running | Layout recalculates; no stale cover-screen bounds |
| Cold start and first game launch | Patched engine survives; no optional overwrite while `Ready` |
| Missing/corrupt engine test | Required bootstrap/recovery remains reachable |
| D-pad tap, long hold, release, diagonal, direction change | No 25/350 ms pause; no stuck direction |
| Analog stick | Behavior remains unchanged |
| Two common controllers where available | Key-only and HAT-axis paths both behave correctly |

Also inspect for crashes, verifier errors, plugin handshake failures, unexpected
network/update loops, title bars, cutout overlap, and distorted full-screen
rendering. Redact test logs before retaining or sharing them.

### 8. Publish source-only support

Before merging or releasing:

- run tests and repository secret/binary scans;
- inspect staged files and ignored files;
- ensure inputs, outputs, decoded trees, build caches, logs, screenshots,
  backups, and keystores are absent;
- ensure patches contain only the minimum original patch logic/deltas needed;
- publish supported input hashes and source changes, not vendor or rebuilt APKs;
- include upgrade and rollback notes.

Pull requests containing proprietary APKs, large decompiled excerpts, secrets,
or personal/device data must be closed or cleaned before review.

## When an update cannot be safely ported

Leave the version unsupported and explain the blocker without publishing
vendor code. Appropriate blockers include an unknown signer, ambiguous patch
anchors, changed plugin trust/identity design, a D-pad path that cannot be
validated, or missing physical-device coverage for configuration changes.

It is safer for users to stay on the last known build than to receive an
unverified patch that can break input, updates, accounts, or app data.
