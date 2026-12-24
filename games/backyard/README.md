# Backyard

The house and garden of [Backyard POV](https://github.com/RezAIT00/agent-demos/tree/main/prompts/backyard-pov), a one-minute film made in Blender by a team of agents. You start in the armchair; press W to get up.

## Get and regenerate the assets

Neither the scene nor anything made from it is in this repository. From the top folder:

    ./make backyard fetch      download the scene (1.1 GB, 1.1 GB more while unpacking) and check it
    ./make backyard play       make everything from it (about 80 s, 2.9 GB in build/) and play

`fetch` takes [backyard-pov-blender-scene.zip](https://github.com/RezAIT00/agent-demos/releases/tag/backyard-pov-scene) from the film's own release page and unpacks it to `games/backyard/scene/`.

To free the space again: `./make backyard clean` and `rm -r games/backyard/scene`.

## Credits

Film and scene by [RezAIT00](https://github.com/RezAIT00/agent-demos). Copyright of both belongs to RezAIT00. The scene's own README asks everyone who shares something made from it to keep the credits. The models, scans and pictures in it are by other people and listed in [CREDITS.md](CREDITS.md): keep that file with the game. The film's sound recordings are for the film only and are not used here.
