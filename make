#!/bin/zsh
# ./make GAME [step ...]   builds a game from its Blender scene, see docs/PIPELINE.md. ./make alone lists games and steps.
cd "${0:h}"
for b in "$BLENDER" /Applications/Blender.app ~/Applications/Blender.app; do [[ -n $b && -x $b/Contents/MacOS/Blender ]] && export BLENDER=$b && break; done
[[ -x $BLENDER/Contents/MacOS/Blender ]] || { echo "Blender 5.2 is missing. Install it or say where it is: export BLENDER=/path/to/Blender.app"; exit 1 }
py=($BLENDER/Contents/Resources/*/python/bin/python3.<->(N)); exec $py[1] -B pipeline/make.py "$@"
