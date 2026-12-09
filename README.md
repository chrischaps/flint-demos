# Flint demos

Whole scenes made with [Flint](https://github.com/chrischaps/Flint), the
CLI-first game engine: short films that play themselves and places to walk
through. Each is a folder of TOML, Rhai scripts and its own models, and every
frame is drawn live by the engine.

| Demo | What it is |
|---|---|
| [Plaintext](demos/plaintext/README.md) | 52 s. A roof garden above a city at night, in the rain. An old terminal wakes, the world turns into the text it is written in, and morning comes back when one number in the scene's own file is retyped. |
| [Kindling](demos/kindling/README.md) | 52 s. A stone circle among living trees, drawn as a plan, a sketch and a wash, then lit. One script cuts and fades five looks and flies the camera. |
| [Understudy](demos/understudy/README.md) | A 28 s loop. A wooden mannequin walks out of a live clearing through a torn page into a world drawn in pencil, laid out as comic panels. |
| [Relief](demos/relief/README.md) | An island grown from one terrain recipe, shown round in nine stations or walked: splat layers, grass, a heightfield, `terrain_height`, light and looks. The terrain package's showcase. |
| [The Luminarium](demos/luminarium/README.md) | A hall of PBR stone, wood and tile under many coloured lights and cascaded shadows, to walk through. |
| [Murmuration](demos/murmuration/README.md) | A night garden of particle effects round a flock of four thousand motes, shown round in twelve stations, a live bench among them. The particles package's showcase. |
| [Cascade](demos/cascade/README.md) | A stone hall round a marble machine that plays itself, shown round in thirteen stations or walked: bodies, shapes, bounce and friction, joints and motors, layers, rays, paths, and a live bench. The physics package's showcase. |
| [Soundings](demos/soundings/README.md) | A stone mole in sea fog where every light is a sound and every meter is the mixer's own reading: bell buoys, a horn across the water and its echo, a cutter going past, and a tide organ in its chamber, shown round in fifteen stations or walked. Placed sounds, rolloff, left and right, Doppler, pitch, loops and fades, a scene's own buses, a duck, low-passes, reverb and echo, triggers, the mixer's clock, and a live bench. The audio package's showcase. |

`demos/index.toml` lists them with a topic and a line each.

## In the browser

Every demo plays on [play.chaps.dev](https://play.chaps.dev/), on
WebAssembly and WebGPU: `?game=plaintext`, `kindling`, `understudy`,
`relief`, `luminarium`, `murmuration` or `soundings`. The site
([chrischaps/play.chaps.dev](https://github.com/chrischaps/play.chaps.dev))
lists each in its `games.toml` as one scene of this repo at a pinned commit
(Flint#1803), packed with what it reaches and nothing else, so a demo's
bundle is its own folder plus the engine's schemas. Its card's picture is
`web/poster.jpg` beside the scene.

To try one locally the way the site builds it:

```bash
engine/target/release/flint export web demos/relief/relief.scene.toml --out site
python -m http.server -d site
```

The bundle holds only the files a scene, spec, script or model names, so a
path a script builds at run time (`` `strata/${name}.scene.toml` ``) never
gets in: write each such path out whole. `flint bundle <scene> --list
--dry-run` shows what goes in, and `flint-player --bundle <pack>` plays from
it alone.

## Playing one

The engine is carried as a git subtree at `engine/`. Build it once (a
release build; it takes a few minutes and a few GB):

```bash
cargo build --release --manifest-path engine/Cargo.toml
```

Then, from this folder:

```bash
engine/target/release/flint play demos/plaintext/plaintext.scene.toml
engine/target/release/flint examples --dir demos            # every demo
engine/target/release/flint render demos/kindling/kindling.scene.toml --scripts --time 21 -o strike.png
```

The demos' own notes write these as `flint ...` and `flint-player ...`:
put `engine/target/release` on your PATH, or use a Flint checkout's
binaries, as long as they are built from the same engine.

## Taking an engine update

```bash
git remote add flint-engine https://github.com/chrischaps/Flint.git   # once
git subtree pull --prefix=engine flint-engine main --squash
cargo build --release --manifest-path engine/Cargo.toml
engine/target/release/flint check demos
engine/target/release/flint examples --dir demos --check
```

The squash hides the engine's commit subjects; `bash engine/scripts/changelog.sh since <day of the last pull>`
lists every change a project can notice since then. Then play each demo
once and watch the log.

## Adding a demo

A folder under `demos/` with its scene, its scripts and whatever it alone
uses (`models/`, `specs/`, `particles/`, `fonts/` beside the scene). Models
and textures that several demos share live in `demos/models/` and
`demos/textures/`: the engine looks beside the scene, then in each folder
above it up to this root, then in `engine/`. Add an entry to
`demos/index.toml`, and run `flint check` and `flint examples --dir demos --check`.

Engine bugs and wishes a demo runs into go to
[Flint's issues](https://github.com/chrischaps/Flint/issues), not here.

## Licences

Flint is MIT-licensed (its `Cargo.toml`), and the demos' own scenes, scripts
and models are offered on the same terms. Understudy's lettering is Patrick
Hand under the SIL Open Font License
(`demos/understudy/fonts/PatrickHand-OFL.txt`). `demos/models/` and
`demos/textures/` are copies of files in Flint's `examples/`.
