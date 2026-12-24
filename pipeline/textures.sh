#!/bin/zsh
# Converts the baked EXR pictures to GPU textures: textures.sh BK_OUT ASSETS [name...]
cd "$(dirname "$0")/.."; O=$1; A=$2; shift 2; T=target/release/mktex
for n in ${@:-$(cd $O; ls *.exr | sed 's/.exr//')}; do case $n in ref_*) ;; card_*) $T card $O/$n.exr $A/$n.tex 6 ;; a_body) $T srgb $O/$n.exr $A/$n.tex ;; *) $T hdr $O/$n.exr $A/$n.tex ;; esac; done
