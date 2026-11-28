# Murmuration

A garden at night kept by particles. Eleven exhibits stand on a ring round a
black pool, and each shows one thing the particles package does. Over the
water four thousand motes from a single emitter fold and stream like
starlings. Murmuration is the package's showcase in three ways. It is a tour
of what the package can do. It is a source of stills and video for Flint's
docs. And it is a bench for trying the package's settings and finding out
what it can't do yet.

```bash
flint play demos/murmuration/murmuration.scene.toml
```

It starts on autoplay: twelve stations, 16 s each, with the camera flying
between them. Each station has a few lines about what you're looking at and
a readout of the settings behind it, and a live count of the particles
the exhibit has alive (`particle_count`). Take over whenever you like:

| Key | |
|---|---|
| Left, Right (or Q, E), 1 to 9, 0 | step through the stations (0 is the tenth) |
| P | hold autoplay, or play on |
| B | burst this station's exhibit now (`emit_burst`) |
| O | solo: stop every other exhibit (`stop_emitter`), so this one stands alone |
| Space | launch a lantern now |
| F3 | the engine's Particles panel: alive counts, budget, play, stop and burst for every emitter |
| H | hide the words |
| at the bench: Up, Down / - and = / R | pick a key, change its value, put everything back |

## The stations

| | Station | What it shows | Where |
|---|---|---|---|
| 1 | Murmuration | one emitter with an attractor, a vortex and a noise field, flown over the pool by the script, so the forces it carries drag the flock after it | `particles/murmuration.particles.toml` |
| 2 | Four shapes | point, sphere, cone, box, with slow motes that draw the shape they were born in | inline `particle_emitter`s in the scene |
| 3 | Over a life | one five-key colour curve read `linear`, `smooth` and `step` side by side; size, alpha and `speed_curve` over life; two columns `extends` the first | `curves` |
| 4 | Forces | one fountain five times in one effect: wind, drag, noise, vortex, attractor, each force in its emitter's axes (`local_axes`) | `forces` |
| 5 | Timelines | bursts with no rate: a metronome, a heartbeat, a coin that skips at random (seeded) | `bursts` |
| 6 | Sub-emitters | fireworks: rockets that trail sparks (`on_life` by the metre) → `on_death` bloom → a willow trailing glitter (`on_life` by the second) → `on_death` crackle, `on_birth` flash | `fireworks` |
| 7 | Four blends | `alpha`, `premultiplied`, `additive`, `multiply` on the engine's own soft disc, rising from a dark screen into a pale one; only `blend_mode` differs | `blends` |
| 8 | Speed | sparks with and without `stretch`, and rain | `speed` |
| 9 | Pictures | a 4 x 1 sheet of leaves (`random_start_frame`), a 4 x 4 flipbook (`animate_frames`), a glint | `leaves`, `blooms` |
| 10 | In motion | a comet: world-space trail by the metre (`emission_per_meter`, `inherit_velocity`), local halo | `comet` |
| 11 | From a script | sky lanterns: `play_effect` (six at the start, prewarmed, already climbing), `set_effect_param` (`x`, `y`, `z`, `emission_scale`), `stop_effect`, and `effect_alive` / `effect_count` until the last ember is out; a one-shot `ripple` | `lantern`, `ripple` |
| 12 | The bench | one inline emitter retuned live with `set_field`: rate, lifetime, speed, spread, gravity, damping, size, shape, blend, stretch, colour | `[entities.bench]`, `[[bench]]` in `tour.toml` |

The stations are data. `tour.toml` holds each one's words, its camera, and
the exhibit entities that B and O act on. `scripts/murmuration.rhai` reads it
with `load_data`. So do the bench's keys and values, and the list of changes
the bench walks through on autoplay. Edit the file and reload the scene to
try another framing or another range.

## A test bed

Every effect is one file in `particles/`, opened by the editor:

```bash
flint edit demos/murmuration/particles/fireworks.particles.toml
flint edit demos/murmuration/particles/fireworks.particles.toml --render out.png --anim-time 3 --distance 30 --target=0,8,0
```

`flint play` reloads an effect file when it's saved. Every exhibit renders
headless too, which is the quickest loop:

```bash
FLINT=engine/target/release/flint python demos/murmuration/tools/look.py 5 4          # slot 5 (the blends) at t = 4 s, no scripts
FLINT=engine/target/release/flint python demos/murmuration/tools/stations.py 9 1280   # all twelve stations with scripts, 9 s in, on one sheet
FLINT=engine/target/release/flint python demos/murmuration/tools/stations.py 0.1 1280 # the first frame: every effect already warm
```

`flint check demos/murmuration` loads every effect file, so a typo, an
`extends` that names no emitter or a value of the wrong form is an error
naming its file, its emitter and its key before anything plays.

## What it's made of

- `particles/`: 12 effects and 3 images, all hand-written apart from the
  images, which `python demos/murmuration/tools/sprites.py` draws (leaves,
  glint, the bloom flipbook). Every pixel is computed, so the same files
  come out every run. Variations are written as differences: an emitter
  `extends` another of its file (the curves' columns, the forces' fountains,
  the blends' puffs, the rockets, the stretched sparks).
- `murmuration.scene.toml`: written by `python demos/murmuration/tools/build_scene.py`,
  which places the eleven plinths on their ring, each turned to face the
  pool. Edit that script and run it again rather than editing the scene. The
  shapes exhibit and the bench are inline `particle_emitter`s and are
  written there too.
- `scripts/murmuration.rhai`: the director. It runs the tour, flies the flock
  and the comet, launches the lanterns and retunes the bench.

Lighting is a moon, a sky with stars and a few low point lights. Particles
are unlit and give no light, so each plinth's lamp is tinted to its exhibit
to fake the glow.

## Stills and video

The tour runs on game time, so a stepped capture draws the same frames every
run. `murmuration.shots.toml` films the whole tour with its words, and each
station clean (no words, no flight in, 18 s):

```bash
flint capture demos/murmuration/murmuration.shots.toml --encode mp4   # captures/murmuration/<shot>/main.mp4
bash demos/murmuration/tools/stills.sh                                 # renders/murmuration/still_NN_<id>.png
```

A station take picks its station through an expression timeline
(`shots/timelines/NN_<id>.timeline.json`: `{"station": N, "cut": true, "captions": false}`).
Any run can do the same: `flint play demos/murmuration/murmuration.scene.toml
--expression-timeline demos/murmuration/shots/timelines/06_fireworks.timeline.json`.
Every effect is prewarmed, so a take is full from its first frame. The
flock is warmed only 4 s, since a prewarm warms it standing still and the
director flies it (see below), so it gathers as it goes and the stills come
from 14 s in.

## What it leans on

Particle effect assets (`*.particles.toml`) and inline `particle_emitter`s:
every shape, curves with all three interpolations, all five forces, burst
timelines with cycles and probability, `on_death`, `on_birth` and
`on_life`, `extends`, `prewarm`, forces under `local_axes`, all four blends,
`sort`, `stretch`, textures, sprite sheets and flipbooks, `world_space`,
`emission_per_meter`, `inherit_velocity`, `budget`, and `emit_burst`,
`start_emitter`, `stop_emitter`, `play_effect` (with and without a prewarm),
`set_effect_param`, `stop_effect`, `particle_count`, `effect_count`,
`effect_alive` and `set_field` from a script. Beyond the
package it uses `sky` stars and the moon's disc, bloom, `load_data`,
expression timelines and `flint capture`.

## What the engine didn't have, and has now

Building Murmuration turned up nine gaps, filed as Flint issues. All nine
are fixed in the engine this demo pulls, and each fix took a workaround out
of the files:

| Issue | What was missing | What Murmuration does now |
|---|---|---|
| Flint#1722 | `premultiplied` and `multiply` drew the soft disc as a square, and multiply brightened | the blends use the engine's own disc; `disc.png`, `disc_premultiplied.png` and the multiply colour that faded to white are gone |
| Flint#1723 | `size = 0.06` failed the whole file, naming nothing | every square size is a number |
| Flint#1724 | `flint check` passed effect files that failed to load | `flint check` loads all twelve; an `extends` typo is an error with a did-you-mean |
| Flint#1725 | forces stayed in world axes when `local_axes` turned the emitter | the forces are one effect with five offset fountains, not five files and five entities |
| Flint#1726 | a script couldn't read a particle count or ask if a handle was alive | each station shows its exhibit's live count, the header the garden's; lantern handles are kept until `effect_alive` says they're out |
| Flint#1727 | `--script-time` with `--particle-time` dropped the scripts' motion | both flags work together; the caveat is gone from this file |
| Flint#1728 | no prewarm: every effect started empty | every looping effect and both inline emitters open warm; six lanterns start the night already aloft |
| Flint#1729 | an emitter couldn't extend another | five effects write their variations as differences |
| Flint#1730 | a particle couldn't emit while it lived | rockets trail sparks by the metre, and the gold bloom is a willow trailing glitter |

### Still open

- A prewarm warms an emitter where it stands, so a flown one gathers round
  its first position: the flock, prewarmed fully, opens as a hot knot the
  attractor drew in, not a flock. It's warmed 4 s instead and gathers as it
  flies (Flint#1760).
