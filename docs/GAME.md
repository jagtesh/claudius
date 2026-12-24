# game.toml

Metres and degrees, Z up, as in Blender. Names are matched by regular expressions (`'^DOOR_'`). A misspelled key stops the build and tells you which ones exist. Only `[scene]` is required.

## The scene

    title = "Backyard"
    id = "game.backyard"            # for the Mac app
    hello = "Click to walk around"  # under the title

    [scene]
    blend = "scene.blend"           # and/or: script = "scene.py", run by Blender after the file is opened
    download = "https://..."        # optional: a zip with the scene, for ./make NAME fetch. blend must then lie in a folder of its own
    sha256 = "..."                  # and its checksum
    frame = 1200                    # the moment that is exported
    skip = '^HELPER_'               # objects to leave out
    keep = '^HELPER_lamp'           # exceptions from skip
    sun = "Sun"                     # if there is more than one sun lamp
    world_set = { "Background.Strength" = 0 }   # values of world nodes, for the sky picture only

Without a sun lamp, the sun of a sky texture is measured and used.

## Start and player

    [start]
    at = [0, 0]           # without it: where the scene's camera is. A third number says which height
    facing = 0            # 0 looks along +Y, 90 along -X
    pitch = -10
    seat = "armchair"     # start sitting on a [[seat]] instead

    [player]
    eye = 1.68
    seated_eye = 1.13
    walk = 1.4            # metres per second
    run = 3.1
    radius = 0.21
    view = 82             # degrees from left to right

    [[seat]]
    name = "armchair"
    at = [-1.75, -4.15]
    facing = 8

## Doors

    [[door]]
    name = "front door"        # shown as "Open the front door"
    parts = '^DOOR_front'      # these objects and everything parented to them move
    open = -100                # how far it turns, + is anticlockwise from above

The rest comes from the object: its origin is the hinge. To say it yourself: `hinge = [x, y]`, `width`, `closed` (where the leaf points; 0 is +X). If the door already stands open in the scene: `posed`, by how much. Up to eight doors.

## Rooms and light

    [[room]]
    object = "ROOM_kitchen"    # an empty in the shape of a box, around one real room
    air = 0.008                # how dusty

    [outside]
    air = 0.0016

Rooms are optional, but without them indoor light is noisy. Give each real room its own box. In a room, rays are aimed at its windows. The windows are the scene's light portals (area lights with Portal ticked, as for Cycles), or:

    [[opening]]
    center = [0, 0, 1]
    half = [0.45, 1]           # half width, half height
    normal = [0, 1, 0]         # pointing out of the room

Instead of `object` a room can have `min`, `max` and `turn` (degrees, about its own centre). More keys for rooms, all optional: `exposure` (usual brightness, log2; steadies the eyes; needs one in `[outside]` too), `white` (the colour taken for white there), `glow` (first guess of the light).

## Things that move, sounds, ground

    [[moves]]                  # the first match counts
    match = '^GRASS_'
    as = "grass"               # grass, leaf, plant, tree or float. Grass is also pressed down by feet
    [wind]
    direction = [0.94, -0.34]
    strength = 1

    [[surface]]
    match = '^PATIO'
    sounds = "stone"           # wood (if nothing matches), carpet, stone, grass
    [sound]
    birds = true
    crickets = false
    clock = false

    [walk]
    area = [-8, -8, 8, 17]     # x and y from, x and y to. Without it: 20 m around the start
    cell = 0.04                # finer is slower
    step = 0.22                # the highest step
    head = 1.75
    furniture = '^SOFA'        # blocks the way, but cannot be climbed
    ignore = '^CURTAIN'        # one can walk through it

Solid objects can be walked on if they are level enough for a foot. Plants and trees only block.

## Materials and strands

    [materials]
    glass = 'tumbler'          # see-through things made of a cut-out. Real glass and plain panes are found without help
    layered = '^stain'         # thin see-through layers, drawn without noise
    [strands]
    thickness = 1.2            # hair curves
    points = { RUG_fringe = 5 }

## Character

    [character]                # needs the MHR body rig
    rig = "BODY_rig"
    frame = 610                # a frame in which it stands upright
    legs = ["BODY_jeans"]
    upper = ["BODY_torso"]
    hidden = ["BODY_head"]     # casts a shadow, but you do not see it
    smooth = ["BODY_jeans"]

## Tests

    [[view]]                   # for ./make NAME compare. Without any: the scene's camera
    name = "door"
    at = [-1.7, -3.6, 1.7]
    forward = [0.38, 0.91, -0.14]
    up = [0, 0, 1]
    fov = 78
    frame = 160                # for Cycles, if the scene is animated
    doors = 1                  # for the engine: 0 shut, 1 open. Cycles shows them as they are in that frame
    seated = false

    [[check]]                  # a walk, taken after every build
    go = [-0.25, -1.3]         # must get there
    [[check]]
    blocked = [0, 1]           # must not get there
    [[check]]
    face = 0                   # turn (or face_to = [x, y]) ...
    use = true                 # ... and press E: a door or seat must answer
    run = true
