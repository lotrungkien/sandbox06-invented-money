#!/bin/bash
# Re-download the CC0 recordings and rebuild sounds/ (only needed if you want to change lib_build.py).
set -e
cd "$(dirname "$0")"
mkdir -p _sources && cd _sources
if [ ! -d ken ]; then
  git clone -q --filter=blob:none --no-checkout --depth 1 https://github.com/ETdoFresh/kenney.nl.git ken
  (cd ken && git sparse-checkout init --no-cone && printf "kenney_rpgaudio/\nkenney_impactsounds/\nkenney_casinoaudio/\n" > .git/info/sparse-checkout && git checkout -q)
fi
if [ ! -d lib ]; then
  git clone -q --filter=blob:none --no-checkout --depth 1 https://github.com/Robj1925/free-sfx-library.git lib
  (cd lib && git sparse-checkout init --no-cone && printf "sounds/lavender-cc0-sounds/80-CC0-creature-SFX/\nsounds/lavender-cc0-sounds/80-CC0-creature-sfx-2/\nsounds/lavender-cc0-sounds/warfork-cc0/sounds/players/\nsounds/lavender-cc0-sounds/100-CC0-SFX/\nsounds/lavender-cc0-sounds/80-CC0-RPG-SFX/\n" > .git/info/sparse-checkout && git checkout -q)
fi
cd .. && python3 lib_build.py
