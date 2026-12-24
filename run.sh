#!/bin/zsh
cd "$(dirname "$0")"
if command -v rustup >/dev/null; then exec rustup run stable cargo run --release -p backyard; else exec cargo run --release -p backyard; fi
