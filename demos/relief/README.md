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
| Left, Right (or Q, E), 1 to 9 | step through the stations |
| P | hold autoplay, or play on |
| Tab | walk the island from where the camera is (WASD, the mouse, Shift, Space); Tab again for the tour |
| T | the sun: morning, day, dusk, then the station's own |
| L | the next look: watercolor, ink, graphite, coloured pencil, blueprint, charcoal, none |
| B | let four more boulders go |
| R | the recipe, built layer by layer (the strata, below) |
| H | hide the words |

## The stations

| | Station | What it shows | Live readout |
|---|---|---|---|
| 1 | Relief | the island from the air: 513 x 513 heights in 8 x 8 chunks | land area, peak |
| 2 | One recipe | `land/relief.terrain.toml` and what `flint gen` makes of it | the recipe's counts |
| 3 | Four layers | sand, grass, earth and rock meeting on the mountain's flank | each layer's share of the land |
| 4 | Grass | a slow walk through the blades at knee height | the ground under the lens |
| 5 | Underfoot | boulders rolling down the heightfield into the sea | how many, how low |
| 6 | terrain_height(x, z) | lanterns raised onto the ridge, a wisp skimming it at dusk | the height under the wisp |
| 7 | Light and weather | the sun going down over the erosion's gullies | the sun's elevation |
| 8 | Looks | the terrain under five looks | the look |
| 9 | Walk it | where to start walking | |

The stations are data. `tour.toml` holds each one's words, its camera
(an orbit, a dolly or the wisp) and its sun, and `scripts/relief.rhai` reads it
with `load_data`. Edit it and reload to try a different framing.

## The land is three recipes and a seed

Nothing here is painted:

- `land/relief.terrain.toml`: the heights and the splat map. Six height layers
  run in order (perlin hills, a ridged spine kept with `max`, a slow regional
  swell `multiply`ed in so the land gathers into an island, the sea floor
  flattened, then hydraulic and thermal erosion), and five splat rules.
  `flint gen demos/relief/land/relief.terrain.toml -o demos/relief/land/relief.png`
  bakes `relief_height.png` (16-bit) and `relief_splat.png` in about 0.1 s,
  the same bytes every run.
- `land/{grass,earth,rock,sand}.procgen.toml`: the four layer textures,
  `texture_v1` pipelines of noise and a colour ramp, seamless.
  `flint gen demos/relief/land/grass.procgen.toml -o demos/relief/land/grass.png`
  writes `grass_color.png`, and the same for the others.
- Seed 70, found by baking 160 seeds and keeping the ones whose land stays
  clear of the map's edge. That was the only good one (Flint#1694).

`python demos/relief/tools/preview_maps.py demos/relief/land/relief out.png`
draws a baked pair side by side, shaded relief and splat colours, which is the
quickest way to judge a seed or a change to the recipe before rendering.

The scene sinks the island 51 m (`transform.position = [-256, -51, -256]`) so
the sea, an `ocean` at y = 0, stands 2 m above the highest point of the
heightmap's border.

## The strata

`strata/` is the recipe cut after each height layer: six specs and six scenes,
written by `python demos/relief/tools/strata.py` from the island's spec. Bake
them with

```bash
for s in demos/relief/strata/*.terrain.toml; do flint gen "$s" -o "${s%.terrain.toml}.png"; done
```

Press R on the tour to go to the first stratum; Left and Right load the next and
the one before (the terrain is cleared and built again each time), and Escape
goes back to the island. Each stratum's words are its own layer, read from its
spec by `scripts/strata.rhai`.

## Stills and video

The tour runs on game time, so a stepped capture draws the same frames every
run. `relief.shots.toml` films each station clean (no words, no flight in) and
the whole tour with its words:

```bash
flint capture demos/relief/relief.shots.toml --encode mp4      # captures/relief/<shot>/main.mp4
bash demos/relief/tools/stills.sh                               # renders/relief/: strata and station stills
```

A station take picks its station through an expression timeline
(`shots/timelines/N_<id>.timeline.json`: `{"station": N, "cut": true, "captions": false}`).
Any run can do the same: `flint play demos/relief/relief.scene.toml --expression-timeline
demos/relief/shots/timelines/4_grass.timeline.json`. `clean.timeline.json` only
hides the words.

A headless `flint render --scripts` gets the tour's cameras, light and looks
right, but not the boulders, because physics doesn't run there. Use the
player's frames for station 5.

## What it leans on

Terrain (`terrain` component: heightmap, splat map, four layers, grass),
`flint gen` with `terrain_v1` and `texture_v1`, the physics heightfield and
dynamic bodies spawned from a script, `terrain_height`, `ocean` with shore
foam, `sky`, cascaded shadows, fog, looks with `prepare_look`, `load_data`,
`load_scene`, expression timelines, `flint capture`.

## What the engine didn't have

Each of these was hit while building Relief. The workarounds are in the files.

- `terrain_height` ignores the terrain's transform: `gnd()` in the script adds
  the corner back (Flint#1691).
- The debug views (wireframe, normals, UV) don't draw the terrain, so its
  chunks can't be shown (Flint#1692).
- Hydraulic erosion's `iterations` counts single raindrops (60 changed 1,300
  of 263,169 texels), and at 120,000 it leaves axis-aligned streaks
  (Flint#1693).
- A recipe can't say *where*: no falloff or mask, so the island is a seed
  search (Flint#1694), and multiplying by signed noise turns some seeds into
  speckle (Flint#1695).
- Splat rules have no `slope_min`, and a texel no rule covers is grass at full
  weight, so the sea bed has a sand rule of its own (Flint#1696).
- The scene copies the spec's geometry by hand, and the maps are baked by hand
  (Flint#1697).
- Scripts can't change the grass while it runs, so there's no gust (Flint#1698).
- `flint render --sweep` can't sweep a terrain's settings or the sun
  (Flint#1699).
- `--target -60,2,120` is refused; write `--target=-60,2,120` (Flint#1700).
- The default font has no arrows, so the key hints say "Left, Right"
  (Flint#1701).
- A shot list's `notes` must be a list, whatever the book says (Flint#1702).
- A scene path with `..` loses its project, so the shot list sits beside the
  scene, not in `shots/` (Flint#1703).
- `flint playtest` has no terrain collider (Flint#1343), so the walk is checked
  by playing it.
