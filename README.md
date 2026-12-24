# Backyard

Walk around the house and garden from [Backyard POV](https://github.com/RezAIT00/agent-demos/tree/main/prompts/backyard-pov), a one-minute film made in Blender. A native game in Rust and wgpu.

    ./run.sh          build and play
    ./bundle.sh       make dist/Backyard.app, which runs on other Macs with Apple chips

You start in the armchair. Press W to get up.

| Key | |
|---|---|
| WASD, mouse | walk, look |
| Shift | run |
| E or click | open or close the door, sit down, get up |
| F | full screen |
| Esc | pause. In the pause screen, Q changes the graphics quality |
| F3 | frame rate and position |

## How it works

The film's own scene was reduced and its light baked once with Cycles, so the game shows path-traced light without computing it.

| Part | Method |
|---|---|
| Rooms, furniture, house, yard | the film's meshes, reduced where it does not show, HDR light and colour in texture atlases (BC6H) |
| Leaves, shrubs, small things | light per vertex, one colour for each side of a leaf |
| Lawn | the film's 26,749 grass clumps in three levels of detail |
| Floor, patio, soil | rendered straight from above. The floor has two versions, door open and door closed, and a live reflection |
| Trees past the fence | one picture per tree. Everything further away is a panorama |
| His legs | the film's trousers and shoes on a small live walk rig, with his shadow and pressed grass |
| Exposure | adapts between room and garden, over the film's range |
| Sound | made in code. The film's recordings are licensed for the film only |

## Files

- `src/`: `player.rs` walking, door, chair and legs. `gfx.rs`, `scene.wgsl`, `post.wgsl` the picture. `audio.rs` the sound. `world.rs` loading and collision.
- `assets/`: what the game loads.
- `pipeline/`: how the assets are made from the Blender scene. `prep.py`, then `bake.py`, `views.py` and `body.py` in Blender 5.2, then `pack.py` and `textures.sh`.

`cargo test --release` walks a simulated player from the chair to the fence and back.
`backyard --shot out.png X Y YAW PITCH DOOR` saves one picture without opening a window.

## Credits

Scene and film by the Backyard POV project. It contains free models, scans and pictures by other people, listed in [CREDITS.md](CREDITS.md). Keep that file with the game if you share it. Font: Figtree (OFL).
