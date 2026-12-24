# The package

`build/NAME/package/` is all the engine loads. Nothing in it depends on Metal except `game.metallib` and `textures.bin` (BC4 and BC7). Metres, Z up. Little-endian. "Word" means 4 bytes.

| File | |
|---|---|
| `level.json` | title, start, player, seats, doors, rooms, openings, sun, sounds, views, checks, joints. Written by `pipeline/place.py`, read by `engine/src/level.rs` |
| `scene.json` | tables that point into geo.bin |
| `geo.bin` | all numbers of the shapes |
| `textures.json`, `textures.bin` | pictures with all their mip levels, and the sky |
| `walk.bin` | the walk map |
| `k.bin` | constants of the materials |
| `game.metallib` | the compiled shaders |

**scene.json.** Offsets count words in geo.bin.
- `meshes[]`: `nv` corners, `nt` triangles, `pos` (3 floats each), `nrm` (octahedral, 2 int16), `idx` (3 uint32 for each triangle), `mat` (uint16 for each triangle), `op` = how many triangles at the front are opaque, `bb` box, `at[40]` = further attributes: UV maps as 2 floats, others as 4 half floats, 0xffffffff if missing. `slots` in `export/mats.json` says which is which.
- `inst`: `o` offset, `n` count, 112 bytes each: 3x4 matrix, colour (4), tint (4), age, glow, random number (floats), then uint32: mesh, visibility mask (1 camera, 2 diffuse, 4 glossy, 8 through glass, 16 shadow), kind (0 still, 1 grass, 2 leaf, 3 plant, 4 float, 5 tree, 6 strands), door + 1 or 0, unused.
- `mats[]`: `fn` function in materials.h, `k` offset in k.bin, `flags` (1 cut-out, 2 glass, 4 may let light through, 8 layered).
- `body[]`: parts of the character, 32 bytes for each corner: position, normal, 4 bone numbers, 4 weights.

**walk.bin.** uint32 length of a JSON header `{w, h, cell, x0, y0}`, the header, then for each cell, in rows from y0 up: blocked (1 byte), sound (1 byte: 0 wood, 1 carpet, 2 stone, 3 grass), height of the ground (float).

**textures.json.** `tex[i]` = `[_, kind, width, height, mips, offset in bytes]`, kind 0 BC4, 1 BC7, 2 BC7 sRGB. `sky` = `[width, height, mips, offset]`, RGB9E5, equirectangular with +Y in the middle.

## Another engine

An engine for another platform needs a reader for these files and its own form of the materials. `export/scene.json` holds the untouched node graphs; `pipeline/shadergen.py` turns them into Metal and is the file to adapt, together with `engine/shaders/nodes.h`. If the platform cannot trace rays, light has to be baked from the same package first.
