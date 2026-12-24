#!/bin/zsh
# Compiles every shader ahead of time into assets/game.metallib (needs Xcode's Metal toolchain: xcodebuild -downloadComponent MetalToolchain)
cd ${0:h}; set -e; T=$(mktemp -d)
for f in rt eye; do xcrun -sdk macosx metal -std=metal3.2 -O2 -ffast-math -mmacosx-version-min=26.0 -Wno-unused-function -Wno-unused-variable -Wno-unused-const-variable -c $f.metal -o $T/$f.air & done; wait
xcrun -sdk macosx metallib $T/rt.air $T/eye.air -o ../assets/game.metallib; rm -r $T
