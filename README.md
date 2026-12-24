# Blender scene in, walkable game out

Give it a Blender scene, or a Python script that builds one, and one short text file. You get a native Mac game with real ray-traced light, in which people can walk around.

    ./make                     list the games and the steps
    ./make pavilion play       build what has changed, then play
    ./make pavilion app        dist/Pavilion.app, runs on other Macs
    ./make pavilion compare    every view rendered by Cycles and by the engine, with the difference in numbers

Two games are here:

| | Scene | Built from nothing in |
|---|---|---|
| `games/pavilion` | a 100-line Python script, start here | about 15 s |
| `games/backyard` | the one-minute film [Backyard POV](https://github.com/RezAIT00/agent-demos/tree/main/prompts/backyard-pov), 1 GB of Blender files (not in this repository: `./make backyard fetch`, see its [README](games/backyard/README.md)) | about 80 s |

## Make your own

1. Create `games/NAME/` with your `scene.blend`, or a `scene.py` that builds the scene.
2. Write `games/NAME/game.toml`. This is enough to walk around:

       title = "My place"
       [scene]
       blend = "scene.blend"
       [start]
       at = [0, 0]

3. Run `./make NAME play`.

Doors, seats, rooms, wind, sounds and tests are a few lines each: see [docs/GAME.md](docs/GAME.md).

You need a Mac with Apple silicon and macOS 26, [Blender](https://www.blender.org) 5.2, Rust, and Xcode with its Metal tools (`xcodebuild -downloadComponent MetalToolchain`). If Blender is not in Applications: `export BLENDER=/path/to/Blender.app`.

## Regenerate the assets

No generated or downloaded file is in this repository. Everything comes back with:

    ./make pavilion                 the scene is a script, nothing to download
    ./make backyard fetch           1.1 GB from the film's release page, checked by its sha256
    ./make backyard

Results go to `build/NAME/`. One step alone: `./make NAME textures`. Start again from nothing: `./make NAME clean`, then `./make NAME`.

## How it works

    scene.blend / scene.py ──┐
                             ├─> plain arrays, shader graphs, sky ──> package ──> engine
    game.toml ───────────────┘        (Blender's last job)          (any engine)  (Rust, Metal)

| Step | Input | Output |
|---|---|---|
| `export`, `sky` | the scene, inside Blender | every mesh, copy, strand and shader graph as plain data; the sky and its sun |
| `shaders` | shader graphs | the same materials as Metal code |
| `textures`, `pack` | pictures, arrays | compressed files that load in a second |
| `level` | game.toml | level.json |
| `walk` | the shapes alone | where one can walk, how high the ground is, how steps sound. Look at `build/NAME/walk.png` |
| `compile` | | shaders of this game, and the engine |
| `check` | `[[check]]` | a simulated player takes the walk you described |

A step runs only when something it depends on has changed. No step simplifies the scene: the engine traces the original meshes.

The engine knows nothing about any one game. To use another engine, for example one for the web, read the package: [docs/PACKAGE.md](docs/PACKAGE.md).

## Limits

- Light comes from one sun, the sky and glowing surfaces. Lamps are reported and ignored.
- One walkable level at each spot: no bridges to walk both over and under, no upper floors.
- Not translated: volumes and the Refraction shader.
- The character is one particular body rig (MHR). Without one you are a camera whose feet still press down the grass.
- Mac only.

## Files

- `make`, `pipeline/`: the steps above. `pipeline/game.py` checks game.toml.
- `engine/`: the game program. `player.rs` walking, doors, legs. `level.rs` level.json. `world.rs` the walk map. `rt.rs`, `rt.mm`, `shaders/` the light. `shot.rs` pictures and tests without a window. `audio.rs` the sound, all of it made in code.
- `cargo test --release` tests the engine alone.

## Credits

The Backyard scene and film are by [RezAIT00](https://github.com/RezAIT00/agent-demos/tree/main/prompts/backyard-pov). Some of the code is adapted from that project, and copyright of those parts belongs to RezAIT00. The material functions are adapted from Blender's Cycles. Everything is listed in [CREDITS.md](CREDITS.md). Written with Claude Code.
