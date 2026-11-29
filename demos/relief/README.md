# Relief

An island grown from one terrain recipe, to be shown round or to walk. Relief
is the terrain package's showcase: a tour of what the package does, a source
of stills and video for Flint's docs, and a bench for trying its settings and
finding what it can't do yet.

```bash
flint play demos/relief/relief.scene.toml
```

It starts on autoplay: nine stations, 15 s each, the camera flying between
them, with a few lines on each about what you're looking at and one live
number read from the engine. Take over whenever you like:

| Key | |
|---|---|
| ← → (or Q, E), 1 to 9 | step through the stations |
| P | hold autoplay, or play on |
| Tab | walk the island from the foot of the walk station's path (WASD, the mouse, Shift, Space); Tab again for the tour |
| T | the sun: morning, day, dusk, then the station's own |
| L | the next look: watercolor, ink, graphite, coloured pencil, blueprint, charcoal, none |
| B | let four more boulders go |
| R | the recipe, built layer by layer (the strata, below) |
| H | hide the words |

## The stations

| | Station | What it shows | Live readout |
|---|---|---|---|
| 1 | Relief | the island from the air: 513 x 513 heights in 8 x 8 chunks | land area and peak, asked of the ground |
| 2 | One recipe | `land/relief.terrain.toml`, which the scene names and the engine bakes | the recipe's counts |
| 3 | Four layers | sand, grass, earth and rock meeting round the south-east bay | each layer's share of the land |
| 4 | Grass | a slow walk through the blades at knee height, and a gust | the ground under the lens, the wind |
| 5 | Underfoot | boulders rolling down the heightfield into the sea | how many, how low |
| 6 | terrain_height(x, z) | lanterns raised onto the ridge, a wisp skimming it at dusk | the height under the wisp |
| 7 | Light and weather | the sun going down over the erosion's gullies | the sun's elevation |
| 8 | Looks | the terrain under five looks | the look |
| 9 | Walk it | where to start walking | |

The stations are data. `tour.toml` holds each one's words, its camera
(an orbit, a dolly or the wisp) and its sun, and `scripts/relief.rhai` reads it
with `load_data`. Edit it and reload to try a different framing.

## The land is three recipes and a seed

Nothing here is painted, and nothing is baked by hand:

- `land/relief.terrain.toml`: the whole island. Its seven height layers run
  in order: perlin hills, a ridged spine kept with `max`, a slow regional
  swell `multiply`ed in (its `range` holds it to 0.2..1, so it never turns the
  land upside down), an island `falloff` that sinks the border to the sea
  floor, the sea floor flattened, then hydraulic erosion (a droplet for every
  texel) and thermal. Five splat rules paint it by height and slope (grass
  thinning out past 45 degrees, rock on anything steeper than 60 with
  `slope_min`), and `[splat] fallback = 3` makes the sea bed sand. The recipe
  also holds the terrain's textures and its grass.
- The scene names it, `spec = "land/relief.terrain.toml"`, and the engine
  bakes it as the scene loads (about 0.9 s, cached after the first time, the
  same bytes every run). **Save the recipe while `flint play` runs and the
  island is made again**: chunks, grass, physics and `terrain_height`
  together. That makes this file the bench for trying the package's settings.
  `flint gen demos/relief/land/relief.terrain.toml -o out/relief.png` writes
  the two maps if you want to see them.
- `land/{grass,earth,rock,sand}.procgen.toml`: the four layer textures,
  `texture_v1` pipelines of noise and a colour ramp, seamless.
  `flint gen demos/relief/land/grass.procgen.toml -o demos/relief/land/grass.png`
  writes `grass_color.png`, and the same for the others.
- Seed 70. Any seed is an island now (the falloff); 70 is the one the tour's
  cameras were framed on.

`python demos/relief/tools/preview_maps.py out/relief out.png` draws a baked
pair side by side, shaded relief and splat colours. `flint gen` prints each
layer's coverage, and `flint check demos/relief` warns about any key the
scene writes over its recipe.

The scene sinks the island 51 m (`transform.position = [-256, -51, -256]`) so
the sea, an `ocean` at y = 0, stands at 0.51 of the recipe's 100 m.

## The strata

`strata/` is the recipe cut after each height layer: seven specs and seven
scenes, written by `python demos/relief/tools/strata.py` from the island's
recipe. Each scene names its stratum's spec, so there is nothing to bake.

Press R on the tour to go to the first stratum; ← and → load the next and
the one before (the terrain is cleared and built again each time), and Escape
goes back to the island. Each stratum's words are its own layer, read from its
spec by `scripts/strata.rhai`.

## Stills and video

The tour runs on game time, so a stepped capture draws the same frames every
run. `shots/relief.shots.toml` films each station clean (no words, no flight
in) and the whole tour with its words:

```bash
flint capture demos/relief/shots/relief.shots.toml --encode mp4 --strict   # captures/relief/<shot>/main.mp4
bash demos/relief/tools/stills.sh                                          # renders/relief/
```

`stills.sh` renders the strata and the island's chunks (`--debug-mode
wireframe-overlay`, the chunk borders in amber). It also renders two sweeps of
the scene's own fields, `--sweep island.terrain.grass.density=5,15,45,90` and
the tour's three suns as `--sweep "sun.light.direction=..."`, then takes a
frame from the middle of each station's take.

A station take picks its station through an expression timeline
(`shots/timelines/N_<id>.timeline.json`: `{"station": N, "cut": true, "captions": false}`).
Any run can do the same: `flint play demos/relief/relief.scene.toml --expression-timeline
demos/relief/shots/timelines/4_grass.timeline.json`. `clean.timeline.json` only
hides the words.

A headless `flint render --scripts` gets the orbit cameras, the light, the
looks and the gust right. It doesn't get the boulders, because physics doesn't
run there, or anything placed by `terrain_height`, which reads 0 there
(Flint#1731): the cameras that follow the ground (stations 4, 5 and 9), the
lanterns and the wisp. Use the player's frames for those.

## The walk, tested

`tests/walk.input.txt` and `tests/walk.rhai` play the walk headless. They go
to the grass station, press Tab, sprint up the slope and back for ten
seconds, and measure the player against `terrain_height` on every frame:

```bash
flint playtest demos/relief/relief.scene.toml --input-script demos/relief/tests/walk.input.txt --test-script demos/relief/tests/walk.rhai --exit-after 16.5
```

It passes when the player covers more than 10 m, rises and falls more than
2 m, never sinks below the surface, and is standing on the ground at the end.
It doesn't check that Tab puts the player under the camera, because a script
can't move a character yet (Flint#1733). That check is in the file, commented
out.

## What it leans on

Terrain (a `terrain` made from its recipe with `spec`, four layers, grass
changed at run time), `terrain_v1` (falloff, ranged noise, droplet erosion,
`slope_min`, `[splat] fallback`) and `texture_v1`, the physics heightfield and
dynamic bodies spawned from a script, `terrain_height`, `ocean` with shore
foam, `sky`, cascaded shadows, fog, looks with `prepare_look`, `load_data`,
`load_scene`, expression timelines, `flint capture`.

## What building it found

The first build of Relief turned up thirteen things the terrain package and
its tools couldn't do. Each was filed as a Flint issue and has since been
fixed, and Relief now uses every fix. So does the fix for an older issue,
Flint#1343, which the walk test needed:

| Issue | Was | Now, in Relief |
|---|---|---|
| Flint#1691 | `terrain_height` ignored the terrain's transform | the script asks it directly, with no `gnd()` workaround |
| Flint#1692 | the debug views skipped the terrain | `stills.sh` draws the chunks in wireframe |
| Flint#1693 | hydraulic erosion counted single raindrops | `rainfall = 1.0`: a droplet a texel carves the gullies |
| Flint#1694 | a recipe couldn't say where the land was, so the island was a seed search | an island `falloff`, so any seed is an island |
| Flint#1695 | multiplying by signed noise turned land upside down | the swell has `range = [0.2, 1.0]` |
| Flint#1696 | no `slope_min`, and uncovered texels became grass | rock finds the cliffs, and the sea bed is the sand fallback |
| Flint#1697 | the scene copied the spec by hand, and the maps were baked by hand | `spec = "land/relief.terrain.toml"`, baked again on save |
| Flint#1698 | scripts couldn't change the grass | the grass station's gust |
| Flint#1699 | `render --sweep` couldn't reach components | the grass density and sun sheets |
| Flint#1700 | `--target -60,2,120` was refused | `stills.sh` writes negative targets plainly |
| Flint#1701 | the default font had no arrows | the key hints say ← → |
| Flint#1702 | a shot list's `notes` had to be a list | the tour shot's notes are one line |
| Flint#1703 | a scene path with `..` lost its project | the shot list lives in `shots/` again |
| Flint#1343 | `flint playtest` had no terrain collider | `tests/` walks the island headless (above) |

Still open:

- A script can't move a character: `set_position` lasts one frame
  (Flint#1733), so Tab walks from where the player stands, not from where
  the camera is.
- `terrain_height` reads 0 under `flint render --scripts` (Flint#1731), found
  while re-framing the stations for the new island. Under `flint playtest`
  it reads the ground since Flint#1343 was fixed.
- On the web (Flint#1803), a bundle of the scene didn't carry the terrain's
  four layer textures, since nothing read a `.terrain.toml` for the files
  it names (Flint#1802, fixed with #1803's PR; the site packs with Flint's
  own CLI, so it holds there before this repo's `engine/` catches up). The
  strata were missing too, their paths built at run time from a name:
  `strata.rhai` now writes each scene's path out whole.
