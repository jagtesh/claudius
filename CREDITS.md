# Credits

## The Backyard scene

**Backyard POV** by [RezAIT00](https://github.com/RezAIT00/agent-demos/tree/main/prompts/backyard-pov): the film, its Blender scene and its scripts. The scene is downloaded from its author's release page and is not part of this repository. Copyright of the film, the scene and the scripts, and of the parts of this project borrowed from them (listed below), belongs to RezAIT00.

It contains models, scans and pictures by many people, among them Poly Haven, ambientCG, Google Scanned Objects, the Cleveland Museum of Art, the Metropolitan Museum of Art and artists on Sketchfab. All are listed with their licences in [games/backyard/CREDITS.md](games/backyard/CREDITS.md). Anyone who shares a build of the game must keep that list with it; `./make backyard app` puts it into the app.

## Code that follows other people's work

| Here | From | Copyright |
|---|---|---|
| `engine/shaders/eye.metal`: glare, adaptation, colour response; the exposure rule in `engine/src/rt.rs` | `source/post/` of Backyard POV | RezAIT00 |
| wind in `engine/shaders/rt.metal` | `source/core/wind.py` of Backyard POV | RezAIT00 |
| places, cameras and names in `games/backyard/game.toml` | the Backyard POV scene | RezAIT00 |
| `engine/shaders/nodes.h`: noise, hashes and other shader nodes | [Cycles](https://www.cycles-renderer.org). Changed: rewritten for Metal and shortened | Blender Foundation and contributors, [Apache 2.0](LICENSES/Apache-2.0.txt) |

## Methods

Sampling of visible normals after Eric Heitz, and Jonathan Dupuy and Anis Benyoub. Approximate environment reflection after Brian Karis. PCG random numbers after Melissa O'Neill. Distance transform after Pedro Felzenszwalb and Daniel Huttenlocher.

## Font

Figtree by Erik Kennedy, [SIL Open Font License 1.1](LICENSES/OFL-1.1-Figtree.txt).

## Libraries

winit, glam, bytemuck, cpal, serde, fontdue, png, image, exr, rayon, intel_tex_2 and cc, each under its own open licence. Exact versions are in `Cargo.lock`.

## Inspiration

[rallybench](https://github.com/matthewthedude/rallybench) by matthewthedude, a game made from Blender scripts for WebGPU, prompted the idea of a pipeline with exchangeable scenes. None of its code or assets are used.
