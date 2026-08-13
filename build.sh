#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GAMEHUB_APK=""
PCENGINE_APK=""
KEYSTORE=""
KEY_ALIAS=""
PANEL_RATIO="0.60"
PATCH_REVISION="1"

usage() {
  cat <<'EOF'
Usage: ./build.sh --gamehub FILE [--pcengine FILE] --keystore FILE --key-alias ALIAS [options]

Required:
  --gamehub FILE       Exact supported GameHub 6.1.1 APK
  --keystore FILE      Your persistent local Android signing keystore
  --key-alias ALIAS    Alias in that keystore

Optional:
  --pcengine FILE      Exact PC-engine 101-2 APK; enables persistent D-pad fix
  --panel-ratio N      Cover-screen launcher height, 0.50 through 1.00 (default 0.60)
  --patch-revision N   Local revision 1 through 999 (default 1)
  --help               Show this help

If --pcengine is omitted, the result contains adaptive fold/orientation changes only.

Signing passwords are read without putting them in command arguments. Set
GAMEHUB_KEYSTORE_PASSWORD and GAMEHUB_KEY_PASSWORD for an unattended local
build, or leave them unset to receive hidden prompts. They are never written
to build metadata.

Toolchain: Python 3.10+, JDK 17, Android SDK Platform 36, Build Tools 36.0.0.
Set ANDROID_SDK_ROOT (or ANDROID_HOME) to select the SDK explicitly.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --gamehub) GAMEHUB_APK="${2:-}"; shift 2 ;;
    --pcengine) PCENGINE_APK="${2:-}"; shift 2 ;;
    --keystore) KEYSTORE="${2:-}"; shift 2 ;;
    --key-alias) KEY_ALIAS="${2:-}"; shift 2 ;;
    --panel-ratio) PANEL_RATIO="${2:-}"; shift 2 ;;
    --patch-revision) PATCH_REVISION="${2:-}"; shift 2 ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ -n "$GAMEHUB_APK" ]] || { echo "--gamehub is required" >&2; exit 2; }
[[ -n "$KEYSTORE" ]] || { echo "--keystore is required" >&2; exit 2; }
[[ -n "$KEY_ALIAS" ]] || { echo "--key-alias is required" >&2; exit 2; }
[[ -f "$GAMEHUB_APK" ]] || { echo "GameHub input not found" >&2; exit 2; }
[[ -z "$PCENGINE_APK" || -f "$PCENGINE_APK" ]] || { echo "PC-engine input not found" >&2; exit 2; }
[[ -f "$KEYSTORE" ]] || { echo "Keystore not found" >&2; exit 2; }

command -v python3 >/dev/null || { echo "Python 3 is required" >&2; exit 1; }
command -v java >/dev/null || { echo "JDK 17 is required" >&2; exit 1; }
command -v javac >/dev/null || { echo "JDK 17 compiler is required" >&2; exit 1; }
python3 -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10+ is required"'
JAVAC_VERSION="$(javac -version 2>&1 | awk '{print $2}')"
case "$JAVAC_VERSION" in
  17|17.*) ;;
  *) echo "JDK 17 is required; found javac $JAVAC_VERSION" >&2; exit 1 ;;
esac
python3 - "$PANEL_RATIO" "$PATCH_REVISION" <<'PY'
import sys
ratio = float(sys.argv[1])
revision = int(sys.argv[2])
if not 0.50 <= ratio <= 1.00:
    raise SystemExit("--panel-ratio must be between 0.50 and 1.00")
if not 1 <= revision <= 999:
    raise SystemExit("--patch-revision must be between 1 and 999")
PY
PATCH_REVISION="$(python3 -c 'import sys; print(int(sys.argv[1]))' "$PATCH_REVISION")"

SDK_ROOT="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
if [[ -z "$SDK_ROOT" ]]; then
  for candidate in "/opt/homebrew/share/android-commandlinetools" "$HOME/Library/Android/sdk"; do
    if [[ -d "$candidate" ]]; then SDK_ROOT="$candidate"; break; fi
  done
fi
[[ -n "$SDK_ROOT" ]] || { echo "Set ANDROID_SDK_ROOT to an Android SDK" >&2; exit 1; }
BUILD_TOOLS="$SDK_ROOT/build-tools/36.0.0"
ANDROID_JAR="$SDK_ROOT/platforms/android-36/android.jar"
AAPT2="$BUILD_TOOLS/aapt2"
APKSIGNER="$BUILD_TOOLS/apksigner"
ZIPALIGN="$BUILD_TOOLS/zipalign"
D8="$BUILD_TOOLS/d8"
for tool in "$ANDROID_JAR" "$AAPT2" "$APKSIGNER" "$ZIPALIGN" "$D8"; do
  [[ -f "$tool" ]] || { echo "Required pinned Android SDK tool missing: $(basename "$tool")" >&2; exit 1; }
done

APKTOOL="$ROOT_DIR/.tools/apktool_2.12.1.jar"
[[ -f "$APKTOOL" ]] || { echo "Run ./bootstrap.sh first" >&2; exit 1; }
EXPECTED_APKTOOL="66cf4524a4a45a7f56567d08b2c9b6ec237bcdd78cee69fd4a59c8a0243aeafa"
EXPECTED_HOST="664037e338bc84a815f1b84747fe1d647b96664604107413656291ea645a3fc1"
EXPECTED_PLUGIN="a46269a9d35f64c941c1299b41d74fc8f0d6f27e17eee4f35d62d71ca483978f"
VENDOR_CERT="f6dc89251d2edf60c5721524d59f2dc6373825a73b1b81d031cafeeff31c9775"

sha256_file() {
  python3 -c 'import hashlib,sys; h=hashlib.sha256(); f=open(sys.argv[1],"rb"); [h.update(x) for x in iter(lambda:f.read(1048576),b"")]; print(h.hexdigest())' "$1"
}

require_hash() {
  local file="$1" expected="$2" label="$3" actual
  actual="$(sha256_file "$file")"
  if [[ "$actual" != "$expected" ]]; then
    echo "Unsupported $label input. Expected SHA-256 $expected, got $actual" >&2
    exit 1
  fi
}

require_hash "$APKTOOL" "$EXPECTED_APKTOOL" "Apktool"
require_hash "$GAMEHUB_APK" "$EXPECTED_HOST" "GameHub"
if [[ -n "$PCENGINE_APK" ]]; then require_hash "$PCENGINE_APK" "$EXPECTED_PLUGIN" "PC-engine"; fi

verify_vendor_apk() {
  local file="$1" package_name="$2" version_code="$3" version_name="$4" cert_output actual_cert
  "$AAPT2" dump badging "$file" | grep -F "package: name='$package_name' versionCode='$version_code' versionName='$version_name'" >/dev/null
  cert_output="$($APKSIGNER verify --print-certs "$file")"
  actual_cert="$(printf '%s\n' "$cert_output" | sed -n 's/^Signer #1 certificate SHA-256 digest: //p' | head -1)"
  [[ "$actual_cert" == "$VENDOR_CERT" ]] || { echo "Unexpected vendor signing certificate for $package_name" >&2; exit 1; }
}
verify_vendor_apk "$GAMEHUB_APK" "com.xiaoji.egggame" "123" "6.1.1"
if [[ -n "$PCENGINE_APK" ]]; then
  verify_vendor_apk "$PCENGINE_APK" "com.xiaoji.egggame.plugin.pcengine" "101" "101-2"
fi

if [[ -z "${GAMEHUB_KEYSTORE_PASSWORD:-}" ]]; then
  read -r -s -p "Keystore password: " GAMEHUB_KEYSTORE_PASSWORD
  printf '\n'
fi
if [[ -z "${GAMEHUB_KEY_PASSWORD:-}" ]]; then
  read -r -s -p "Key password (Enter to reuse keystore password): " GAMEHUB_KEY_PASSWORD
  printf '\n'
  if [[ -z "$GAMEHUB_KEY_PASSWORD" ]]; then GAMEHUB_KEY_PASSWORD="$GAMEHUB_KEYSTORE_PASSWORD"; fi
fi
export GAMEHUB_KEYSTORE_PASSWORD GAMEHUB_KEY_PASSWORD

mkdir -p "$ROOT_DIR/work" "$ROOT_DIR/dist"
BUILD_WORK="$(mktemp -d "$ROOT_DIR/work/build.XXXXXX")"
cleanup() {
  case "$BUILD_WORK" in "$ROOT_DIR"/work/build.*) rm -rf "$BUILD_WORK" ;; esac
}
trap cleanup EXIT INT TERM

HOST_DECODE="$BUILD_WORK/host"
PATCHED_PLUGIN_SHA=""
echo "Decoding the exact supported GameHub host..."
java -jar "$APKTOOL" d -f -o "$HOST_DECODE" "$GAMEHUB_APK" >/dev/null

PATCH_ARGS=("$HOST_DECODE" --panel-ratio "$PANEL_RATIO" --patch-revision "$PATCH_REVISION")
if [[ -n "$PCENGINE_APK" ]]; then PATCH_ARGS+=(--with-dpad-fix); fi
python3 "$ROOT_DIR/scripts/patch_host_611.py" "${PATCH_ARGS[@]}"

if [[ -n "$PCENGINE_APK" ]]; then
  echo "Applying the exact PC-engine 101-2 D-pad fix..."
  python3 "$ROOT_DIR/scripts/patch_pcengine_101_2.py" \
    "$PCENGINE_APK" "$BUILD_WORK/pcengine-unsigned.apk" >/dev/null
  "$ZIPALIGN" -P 16 -f 4 "$BUILD_WORK/pcengine-unsigned.apk" "$BUILD_WORK/pcengine-aligned.apk"
  "$APKSIGNER" sign \
    --ks "$KEYSTORE" --ks-key-alias "$KEY_ALIAS" \
    --ks-pass env:GAMEHUB_KEYSTORE_PASSWORD --key-pass env:GAMEHUB_KEY_PASSWORD \
    --v4-signing-enabled false --out "$BUILD_WORK/pcengine-signed.apk" \
    "$BUILD_WORK/pcengine-aligned.apk"
  "$APKSIGNER" verify --verbose --print-certs "$BUILD_WORK/pcengine-signed.apk" >/dev/null
  "$ZIPALIGN" -c -P 16 4 "$BUILD_WORK/pcengine-signed.apk"
  PATCHED_PLUGIN_SHA="$(sha256_file "$BUILD_WORK/pcengine-signed.apk")"

  GENERATED_JAVA="$BUILD_WORK/helper-src/com/xiaoji/egggame/portraitpatch/PcEngineDpadPatchInstaller.java"
  python3 "$ROOT_DIR/scripts/render_helper.py" \
    "$ROOT_DIR/src/com/xiaoji/egggame/portraitpatch/PcEngineDpadPatchInstaller.java" \
    "$GENERATED_JAVA" \
    --host-package com.xiaoji.egggame.portrait \
    --upstream-sha256 "$EXPECTED_PLUGIN" \
    --patched-sha256 "$PATCHED_PLUGIN_SHA"
  mkdir -p "$BUILD_WORK/helper-classes" "$BUILD_WORK/helper-d8" "$BUILD_WORK/helper-smali"
  javac --release 8 -classpath "$ANDROID_JAR" -d "$BUILD_WORK/helper-classes" "$GENERATED_JAVA"
  "$D8" --min-api 29 --lib "$ANDROID_JAR" --output "$BUILD_WORK/helper-d8" \
    "$BUILD_WORK/helper-classes/com/xiaoji/egggame/portraitpatch/PcEngineDpadPatchInstaller.class"
  python3 "$ROOT_DIR/scripts/make_helper_apk.py" \
    "$BUILD_WORK/helper-d8/classes.dex" "$BUILD_WORK/helper.apk"
  java -jar "$APKTOOL" d -f -r -o "$BUILD_WORK/helper-decoded" \
    "$BUILD_WORK/helper.apk" >/dev/null
  HELPER_SMALI="$BUILD_WORK/helper-decoded/smali/com/xiaoji/egggame/portraitpatch/PcEngineDpadPatchInstaller.smali"
  [[ -f "$HELPER_SMALI" ]] || { echo "Generated helper smali is missing" >&2; exit 1; }
  mkdir -p "$HOST_DECODE/smali_classes5/com/xiaoji/egggame/portraitpatch" "$HOST_DECODE/assets"
  cp "$HELPER_SMALI" "$HOST_DECODE/smali_classes5/com/xiaoji/egggame/portraitpatch/"
  cp "$BUILD_WORK/pcengine-signed.apk" "$HOST_DECODE/assets/pcengine_101_2_dpadfix.apk"
fi

echo "Rebuilding, aligning, and signing the clone..."
java -jar "$APKTOOL" b "$HOST_DECODE" -o "$BUILD_WORK/host-unsigned.apk" >/dev/null
"$ZIPALIGN" -P 16 -f 4 "$BUILD_WORK/host-unsigned.apk" "$BUILD_WORK/host-aligned.apk"
FINAL_NAME="GameHub-6.1.1-Fold-r${PATCH_REVISION}.apk"
if [[ -z "$PCENGINE_APK" ]]; then FINAL_NAME="GameHub-6.1.1-Fold-r${PATCH_REVISION}-orientation-only.apk"; fi
CANDIDATE="$BUILD_WORK/$FINAL_NAME"
"$APKSIGNER" sign \
  --ks "$KEYSTORE" --ks-key-alias "$KEY_ALIAS" \
  --ks-pass env:GAMEHUB_KEYSTORE_PASSWORD --key-pass env:GAMEHUB_KEY_PASSWORD \
  --v4-signing-enabled false --out "$CANDIDATE" "$BUILD_WORK/host-aligned.apk"
CERT_REPORT="$BUILD_WORK/certificate.txt"
"$APKSIGNER" verify --verbose --print-certs "$CANDIDATE" > "$CERT_REPORT"
"$ZIPALIGN" -c -P 16 4 "$CANDIDATE"
BADGING="$BUILD_WORK/badging.txt"
"$AAPT2" dump badging "$CANDIDATE" > "$BADGING"
grep -F "package: name='com.xiaoji.egggame.portrait' versionCode='$((123000 + PATCH_REVISION))' versionName='6.1.1-fold-r${PATCH_REVISION}'" "$BADGING" >/dev/null
grep -F "targetSdkVersion:'36'" "$BADGING" >/dev/null
if grep -q "application-debuggable" "$BADGING"; then echo "Refusing debuggable output" >&2; exit 1; fi

if [[ -n "$PCENGINE_APK" ]]; then
  python3 - "$CANDIDATE" "$PATCHED_PLUGIN_SHA" <<'PY'
import hashlib, sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as archive:
    payload = archive.read("assets/pcengine_101_2_dpadfix.apk")
actual = hashlib.sha256(payload).hexdigest()
if actual != sys.argv[2]:
    raise SystemExit(f"embedded plugin digest mismatch: {actual}")
PY
fi

SIGNER_SHA="$(sed -n 's/^Signer #1 certificate SHA-256 digest: //p' "$CERT_REPORT" | head -1)"
[[ ${#SIGNER_SHA} -eq 64 ]] || { echo "Could not read output signer fingerprint" >&2; exit 1; }
METADATA_TEMP="$BUILD_WORK/build-metadata.json"
CHECKSUM_TEMP="$BUILD_WORK/SHA256SUMS"
METADATA_ARGS=(
  --output-apk "$CANDIDATE" --metadata "$METADATA_TEMP" --checksums "$CHECKSUM_TEMP"
  --host-sha256 "$EXPECTED_HOST" --panel-ratio "$PANEL_RATIO" --revision "$PATCH_REVISION"
  --signer-sha256 "$SIGNER_SHA" --java-version "$JAVAC_VERSION"
  --python-version "$(python3 -c 'import platform; print(platform.python_version())')"
)
if [[ -n "$PCENGINE_APK" ]]; then
  METADATA_ARGS+=(--plugin-sha256 "$EXPECTED_PLUGIN" --patched-plugin-sha256 "$PATCHED_PLUGIN_SHA")
fi
python3 "$ROOT_DIR/scripts/write_metadata.py" "${METADATA_ARGS[@]}"

mv -f "$CANDIDATE" "$ROOT_DIR/dist/$FINAL_NAME"
mv -f "$METADATA_TEMP" "$ROOT_DIR/dist/build-metadata.json"
mv -f "$CHECKSUM_TEMP" "$ROOT_DIR/dist/SHA256SUMS"

echo "Built and verified: dist/$FINAL_NAME"
echo "Checksum: $(sha256_file "$ROOT_DIR/dist/$FINAL_NAME")"
