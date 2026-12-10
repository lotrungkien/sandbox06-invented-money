# My AI Society Invented Money. Then the Poor Revolted.

Code behind Sandbox 06 on [@kieen_sandbox](https://www.youtube.com/@kieen_sandbox): 99 simple evolving agents on three
islands, no concept of money, and what they worked out on their own (trade, money, inheritance, theft, guards, revolt).

| Folder | What it is | Needs |
|---|---|---|
| `simulation/` | the experiment itself; every number in the video comes from here | Python 3.10+, numpy, matplotlib |
| `production/scenes/` | builds the 13 Blender shot files from the VO timing (world, villagers, staging, cameras, lights) | Blender 5.x Python (`bpy`) + the character pack (not included) |
| `production/characters/` | posing, hand props and animation retargeting for the villager rigs | same |
| `production/overlay/` | the 2D data overlay: 2560×1440, 24 fps, transparent PNG sequence / ProRes 4444 | Python, Pillow, numpy (ffmpeg optional) |
| `production/sfx/` | character sound effects placed frame by frame from the shot files | Python, numpy, scipy, soundfile |

Start with [`simulation/README.md`](simulation/README.md).

## What is not in this repo
- **Character models and animations** (`SKM_*.FBX`, `MM_*` / `MF_*` clips): third-party assets. To rebuild the shots,
  put them in `assets/characters/` (or point `S06_CHAR_DIR` at them).
- **Blender files and renders.**
- **The narration** (`assets/FullVO.mp3`, `S06_VO`) and the script text (`assets/vo.txt`, `S06_VO_TEXT`, only for re-aligning).
  The word timings it produced are included (`production/scenes/blocks.json`, `production/overlay/timing.json`).

## Production pipeline
```
# one shot file (1-13) -> out/S06_xx_*.blend
blender -b --python production/scenes/build_film.py -- --file 4
#   (or plain `python` where bpy is installed as a module)

# 2D overlay -> production/overlay/frames + .mov
python production/overlay/render_overlay.py

# character sounds -> production/sfx/out/*.wav  (cues.json is included, so this runs without Blender)
python production/sfx/mix_sfx.py
```
Regenerating `cues.json` needs the built shot files: `capture.py` re-runs a build and logs every staged action,
`analyze.py`, `objevents.py` and `heldlist.py` sample motion, cameras and props from the `.blend` files into `work/`,
then `gen_cues.py` turns all of it into cues. `fetch_sources.sh` re-downloads the CC0 recordings and rebuilds `sounds/`.

## Licences
- Code: MIT (see `LICENSE`).
- Fonts in `production/overlay/fonts/`: SIL Open Font License (Anton, Fira Sans), licence files alongside.
- Sounds in `production/sfx/sounds/`: CC0 recordings (Kenney, Lavender CC0 packs, Warfork) plus sounds synthesised by
  `lib_build.py`; see `production/sfx/CREDITS.md`.

## References
- Kiyotaki, N. & Wright, R. (1989). On Money as a Medium of Exchange. *Journal of Political Economy*.
- Granovetter, M. (1978). Threshold Models of Collective Behavior. *American Journal of Sociology*.
