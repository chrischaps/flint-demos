# Cascade

A stone hall in the late afternoon, and in the middle of it a marble machine
that plays itself. Twenty-two marbles climb a lift of fourteen stepping slats,
roll down a brass helix, ring eight chimes and queue for the lift again, for
as long as you leave it running. Round it, on a ring of walnut plinths, eleven
exhibits each show one thing the physics package does.

Cascade is the package's showcase in three ways. It is a tour of what the
package can do. It is a source of stills and video for Flint's docs. And it
is a bench for trying the package's settings and finding out what it can't
do yet.

```bash
flint play demos/cascade/cascade.scene.toml
```

It starts on autoplay: fourteen stations, 16 s each, with the camera flying
between them. Each station has a few lines about what you're looking at and
a live readout from the simulation. Take over whenever you like:

| Key | |
|---|---|
| Left, Right (or Q, E), 1 to 9, 0 | step through the stations (0 is the tenth) |
| P | hold autoplay, or play on |
| Space | this station's action: throw the roller, drop a shape, set out the balls, swing the hammer, drop on the spring, swing the ball, drop at the bench |
| R | reset this station: put the roller back, stand the dominoes up, rebuild the wall, pour the sieve again, reset the bench |
| L | at the sieve: open the top grate (`set_collision_mask(grate, [])`) and close it |
| Tab | walk the hall in first person (WASD, mouse, Space jumps); Tab again returns to the tour |
| F | while walking: throw a marble where you look (`set_velocity`, `ccd`). Walk into a domino or a crate and it gives way |
| H | hide the words |
| at the bench: Up, Down / - and = | pick a key, change its value |

F3 opens the debug panels; its Physics panel counts the bodies, contacts
and joints and turns on the physics view, which draws every collider by
body type, the joints and the contacts over the picture. To start in it:
`flint play demos/cascade/cascade.scene.toml --debug-mode physics`.

## The stations

| | Station | What it shows | What drives it |
|---|---|---|---|
| 1 | A machine that plays itself | 22 dynamic marbles, 14 kinematic slats, two `mesh` tracks, eight chime bars | the director moves the slats; everything else is contact |
| 2 | Contacts, and a sensor | each chime's `on_collision(other, contact)` plays its note as loud as the hit's impulse and glows as bright; the gate's `on_trigger_enter` counts laps | `scripts/chime.rhai`, `scripts/gate.rhai` |
| 3 | Three kinds of body | static (an arch), kinematic (a turntable carrying blocks, a crate breathing with `set_scale`, whose collider is remade at each size), dynamic (a roller the script can only push, every 8 s) | `set_rotation`, `set_scale`, `apply_impulse`, `get_velocity` |
| 4 | Shapes | box, sphere, capsule, cylinder and a barrel on its convex hull, down a chute into a bowl whose collider is its own triangles | spawned bodies, `bounds.shape`, `shape = "mesh"`, `"convex"` |
| 5 | Bounce and grip | restitution 0 to 0.95, the first bounce measured against e²; four frictions (0.3, 0.38, 0.44, 0.7) on a 25-degree slope, each the contact's own | `restitution`, `friction`, `restitution_combine` and `friction_combine = "max"` |
| 6 | Momentum, passed on | 32 dominoes and a hammer on a motored hinge, the fallen counted by `get_rotation` | `set_joint_target` |
| 7 | Four joints | hinge (a free pendulum), prismatic (a plate held up by its motor as a spring), spherical (a rope from a turning crank), fixed (a welded bob) | `joint` |
| 8 | A heavy thing on a chain | seven 2 kg ball-jointed links and a 12 kg ball on a kinematic trolley, into a wall of thirty blocks | a kinematic parent drags its joints |
| 9 | Motors | three hinges chasing one target at stiffness 800, 90 and 30, plotted live against `get_joint_position` | `motor_stiffness`, `motor_damping` |
| 10 | Collision layers | a sieve that sorts red, gold and teal balls by layer: each grate's mask holds one colour; sensors count the trays | `[project.physics] layers`, `layer`, `mask` |
| 11 | Rays | a turning head casts 64 rays a frame; hits drawn as points and normals that fade over 2 s | `raycast`, `draw_line_3d` |
| 12 | Paths | a walker goes mark to mark round a maze; every 8 s a door turns sensor or solid and the grid bakes again round it | `find_path`, `move_along_path` |
| 13 | The bench | one body with ten settings, dropped from 1 to 30 m onto a 2 cm glass pane: through it, or held with `ccd`; the world's gravity from Earth to the Moon | spawned bodies, `set_gravity`, `get_velocity` |
| 14 | What Rapier sees | the machine, then the four joints, in the physics view: every collider as Rapier has it, coloured by body type, the joints' anchors and axes, the contacts | the station's `view = "physics"`: the director calls `show_debug_view` as the camera lands and again as it leaves |

The stations are data. `tour.toml` holds each one's words, its camera and its
readout, and the bench's keys, values and autoplay script.
`scripts/cascade.rhai` reads it with `load_data`. Edit the file and reload the
scene to try another framing or another range.

## A test bed

- The bench is the quickest experiment: pick a shape, size, height,
  restitution, friction, mass, damping, gravity scale, CCD and the world's
  gravity, and drop. Its readout says what became of the body: its speed
  (`get_velocity`), then through the glass, or at rest on the glass or on the
  pad. The pad and the pane have friction and restitution 0 and each body
  says `max`, so the values you set are the contact's.
- `tools/stations.py [T] [width] [stations]` renders every station at T
  seconds in, on one sheet (renders/cascade/), one headless
  `flint playtest --render --expression-timeline` run each.
- `tools/look.sh T "x,y,z,tx,ty,tz" out.png` renders one frame at game time
  T from any camera, headless.
- `tests/machine.rhai` is the machine's playtest, headless (the tracks' mesh
  colliders are made without a renderer). It plays two minutes and passes
  when no marble has left the machine and the marbles have made 40 laps and
  rung 250 chimes (one run: 53 laps, 486 chimes, none lost; ten minutes: 278
  laps, 2,593 chimes, none lost). It logs the spread of the chimes' contact
  impulses, which `chime.rhai`'s volume is scaled to:

  ```bash
  flint playtest demos/cascade/cascade.scene.toml \
    --test-script demos/cascade/tests/machine.rhai --timeout 130
  ```

The director sets the shadows to fit the hall (`set_quality`: 60 m, four
cascades of 4096); the default spreads three of 2048 over 200 m, and a
wall's shadow came out in stair steps.

Measured live at 1080p with vsync off (release, RTX 4070): 270 fps, 3.7 ms a
frame, 1.7 ms GPU, physics 0.11 ms a frame, the director 0.65 ms.

## What it's made of

- `tools/build_scene.py` writes `cascade.scene.toml`, `machine.toml` (the
  numbers the director needs) and the tracks' specs. The lift's slats must
  meet exactly, and the plinths stand on a ring turned to face the middle,
  so the geometry is computed. Edit the builder and run it again rather than
  editing the scene. Each exhibit is a root entity on its plinth with its
  parts as children, so its numbers are in its own frame.
- `specs/cascade_helix.procgen.toml` and `cascade_return.procgen.toml`: the
  tracks (`sweep_v1`, a U-channel swept along a path in 5 cm segments), drawn
  and collided on: each track's `mesh` collider is its own triangles.
- Every box, sphere, capsule and cylinder is drawn by its `bounds`
  (`bounds.shape`), the size of its collider, jointed or not.
  `tools/primitives.py` writes the two shapes bounds can't draw,
  `models/cascade_torus.glb` (the gate) and `cascade_bowl.glb`.
  `tools/sounds.py` synthesises the chimes, eight notes of A minor pentatonic
  as struck bars, into `audio/`. Every vertex and sample is computed, so the
  files are the same every run.
- `scripts/cascade.rhai` is the director. It runs the tour, moves every
  kinematic body, drives the motors, throws the roller, spawns and retires
  the exhibits' bodies, sets the bench's gravity, casts the rays and draws
  the HUD. `scripts/chime.rhai`, `gate.rhai` and `tray.rhai` are the contact
  and sensor scripts.

A joint keeps the offset its two bodies had when it was made, on the first
physics step, after the director's first frame has moved the kinematic
bodies. So the rope hangs under where the crank puts its anchor at time 0,
not under where the scene writes the anchor.

The lift is fourteen kinematic slats in two sets that move in antiphase. Each
slat's top is a brass cap leaning 12 degrees toward the next. When slat i is
up and slat i + 1 is down, i's low edge meets i + 1's high edge and a marble
rolls across, one step every half second. The marbles wait for it single file
in the return channel. An open basin feeding a one-marble gutter jammed
within ten seconds, the classic arch at a hopper's mouth, so the queue is a
channel. A brass lip closes the gap under the top shelf's start: once the
tracks rolled smoothly the marbles came round faster, and one thrown up at
the lift's top came down on the last slat while it was low and rolled on
under the shelf.

## Stills and video

The tour runs on game time, so a stepped capture draws the same frames every
run. Each exhibit starts its cycle when its station is entered, so a station
take starts at the start of it. `cascade.shots.toml` films the whole tour
with its words and each station clean (no words, no flight in, 16 s),
the fourteenth in the physics view it turns on itself:

```bash
flint capture demos/cascade/cascade.shots.toml --encode mp4   # captures/cascade/<shot>/main.mp4
bash demos/cascade/tools/stills.sh                             # renders/cascade/still_NN_<id>.png
```

A station take picks its station through an expression timeline
(`shots/timelines/NN_<id>.timeline.json`: `{"station": N, "cut": true, "captions": false}`).
Any run can do the same: `flint play demos/cascade/cascade.scene.toml
--expression-timeline demos/cascade/shots/timelines/06_dominoes.timeline.json`,
and so can a headless `flint playtest`.

## What it leans on

Static, kinematic and dynamic bodies; box, sphere, capsule, cylinder, convex
and mesh colliders, including mesh colliders made from procgen triangles and
convex ones on spawned bodies; scaled colliders remade at run time;
restitution and friction and their combine rules; `ccd`; hinge, prismatic,
spherical and fixed joints, and joint motors; collision layers and masks
changed at run time; sensors; `on_collision` with its contact and
`on_trigger_enter` / `exit`; `apply_impulse`, `set_velocity`, `get_velocity`;
a body's type changed while it plays; `set_gravity`; `raycast`; `find_path`
and `move_along_path`; the first-person walker, which pushes; the physics
debug view. Beyond the package it uses `sweep_v1` specs, `bounds.shape`,
spatial sounds (`play_sound_at`), `load_data`, `draw_line_3d`,
`draw_world_text`, expression timelines and `flint capture`.

## What the engine gained

Building Cascade filed eighteen tickets against Flint (#1761 to #1778), and its tour one more (#1859).
Seventeen are merged, and Cascade now uses each fix:

- **#1761** A script can push a body. The roller is thrown back up its ramp
  with `apply_impulse`, the readouts read `get_velocity`, and a marble
  thrown in walk mode leaves with `set_velocity`.
- **#1762** `rigidbody.mass` is the body's whole mass. The chain's 2 kg links
  and 12 kg ball weigh what they say.
- **#1763** `restitution_combine` and `friction_combine`. The bounce pads
  and the grip slope say 0, and each ball and block says `max`, so the
  numbers on the labels are the contact's own. The bench does the same.
- **#1764** `get_rotation` reads a body's turn. The dominoes are counted by it.
- **#1765** `rigidbody.ccd`. The bench drops one ball from 30 m through the
  glass, then the same ball with `ccd`, which the glass holds.
- **#1766** The walker pushes dynamic bodies, so walk mode can touch the exhibits.
- **#1767** A ball rolls over a mesh collider's edges. The tracks collide on
  their drawn 5 cm triangles (they had a 25 cm copy each), and the marbles
  go round faster: 53 laps in two minutes, where a run made 47 before.
- **#1768** A spec only `collider.model` names is made. Cascade no longer
  needs it: no collider specs are baked to GLBs.
- **#1769** A headless playtest has the procgen mesh colliders. The machine's
  playtest dropped `--render`.
- **#1770** The physics debug view and the F3 Physics panel. Station 14 shows it.
- **#1771** `bounds.shape`. The cylinder and capsule models and every
  `_look` child are gone.
- **#1772** `on_collision(other, contact)`. Each chime rings as loud as the hit.
- **#1773** A body's fields change while it plays. R puts the roller back by
  making it kinematic, moving it, and making it dynamic again.
- **#1774** Gravity is a setting. The bench's last drop is on the Moon.
- **#1775** `find_path` no longer hitches after the door opens. The door
  runs on the hall's clock, whatever station is on screen.
- **#1776** `flint playtest --expression-timeline`. `tools/stations.py` renders
  each station headless.
- **#1777** A spawned `convex` collider gets its hull. The barrel is
  dropped down the chute with the other shapes.
- **#1859** A script shows a package's debug view. "What Rapier sees" is a
  station on the tour: `show_debug_view("physics", true)` as the camera
  lands, `false` as it leaves, and a view already on (F3, `--debug-mode`)
  is left as the viewer set it (`debug_view_shown`).

Still open:

- A despawned body stays in Rapier and goes on colliding (Flint#1073). The
  director retires a body instead: an empty collision mask, hidden, despawned
  a step later. It falls for ever, still simulated, and the bench counts
  these ghosts.
- `set_position` on a dynamic body is overwritten by physics (Flint#1650);
  #1773's live `body_type` is the way round it.
- `move_along_path` reads and writes a parented entity's local position as
  if it were world, so a walker under its turned exhibit walked off the
  plinth (Flint#1778). The walker has no parent.
