#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
BUILD_DIR="$ROOT_DIR/build"
APP_DIR="$BUILD_DIR/ScreenTranslator.app"
CONTENTS_DIR="$APP_DIR/Contents"
MACOS_DIR="$CONTENTS_DIR/MacOS"
RESOURCES_DIR="$CONTENTS_DIR/Resources"
ZIP_PATH="$BUILD_DIR/ScreenTranslator-macOS.zip"
MODULE_CACHE_DIR="$BUILD_DIR/ModuleCache"

rm -rf "$APP_DIR" "$ZIP_PATH"
mkdir -p "$MACOS_DIR" "$RESOURCES_DIR" "$MODULE_CACHE_DIR"

swiftc \
  "$ROOT_DIR/Sources/main.swift" \
  -parse-as-library \
  -module-cache-path "$MODULE_CACHE_DIR" \
  -O \
  -o "$MACOS_DIR/ScreenTranslator" \
  -framework AppKit \
  -framework ApplicationServices \
  -framework Carbon \
  -framework CoreGraphics \
  -framework Foundation \
  -framework ScreenCaptureKit \
  -framework Vision

cp "$ROOT_DIR/Resources/Info.plist" "$CONTENTS_DIR/Info.plist"
codesign --force --deep --sign - "$APP_DIR" >/dev/null

(
  cd "$BUILD_DIR"
  ditto -c -k --sequesterRsrc --keepParent "ScreenTranslator.app" "ScreenTranslator-macOS.zip"
)

echo "$APP_DIR"
echo "$ZIP_PATH"
