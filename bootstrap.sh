#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APKTOOL_URL="https://github.com/iBotPeaches/Apktool/releases/download/v2.12.1/apktool_2.12.1.jar"
APKTOOL_SHA256="66cf4524a4a45a7f56567d08b2c9b6ec237bcdd78cee69fd4a59c8a0243aeafa"

command -v python3 >/dev/null || { echo "Python 3 is required" >&2; exit 1; }
python3 "$ROOT_DIR/scripts/fetch_apktool.py" \
  "$APKTOOL_URL" "$APKTOOL_SHA256" "$ROOT_DIR/.tools/apktool_2.12.1.jar"
