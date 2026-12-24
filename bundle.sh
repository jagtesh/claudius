#!/bin/zsh
# dist/Backyard.app with everything inside
set -e; cd "$(dirname "$0")"; A=dist/Backyard.app/Contents
if command -v rustup >/dev/null; then rustup run stable cargo build --release -p backyard; else cargo build --release -p backyard; fi
rm -rf dist/Backyard.app; mkdir -p $A/MacOS $A/Resources; cp target/release/backyard $A/MacOS/; cp -R assets $A/Resources/; cp CREDITS.md LICENSE-MHR-Apache-2.0.txt $A/Resources/
cat > $A/Info.plist <<X
<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd"><plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>backyard</string><key>CFBundleIdentifier</key><string>game.backyard</string><key>CFBundleName</key><string>Backyard</string><key>CFBundlePackageType</key><string>APPL</string><key>CFBundleShortVersionString</key><string>0.1</string><key>NSHighResolutionCapable</key><true/><key>LSApplicationCategoryType</key><string>public.app-category.games</string></dict></plist>
X
codesign --force --deep -s - dist/Backyard.app; du -sh dist/Backyard.app
