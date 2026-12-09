# CLAUDE.md

Guidance for agents working in this repository.

## What this is

Demos made with the Flint engine: self-playing films and walkable scenes,
one folder each under `demos/`, listed in `demos/index.toml`. The engine is a
squashed git subtree at `engine/` (Flint's `main`); this repo is a Flint
project like any game, so the engine's own docs apply: `engine/CLAUDE.md`
(commands, the asset search, gotchas) and the scoped CLAUDE.md files it
points to, the script API in `engine/docs/book/`.

## Commands

The binaries are the engine's, built once with
`cargo build --release --manifest-path engine/Cargo.toml` (several GB under
`engine/target/`; check free disk first). Run everything from this root,
where `flint.toml` names the schemas, so no command needs `--schemas`:

```bash
F=engine/target/release
$F/flint check demos                         # every problem, scripts included
$F/flint examples --dir demos --check        # the index matches the folder; each validates
$F/flint play demos/<demo>/<demo>.scene.toml
$F/flint render demos/<demo>/<demo>.scene.toml --scripts --time 12 -o renders/t12.png
$F/flint-player demos/<demo>/<demo>.scene.toml --frame-step 0.0333333 \
  --screenshot renders/f.png --screenshot-every 1 --exit-after 52 --no-activate
```

A headless `flint render` draws no HUD and no world text; the player does.
The films run on game time, so a stepped `flint-player` run draws the same
frames every time.

## Rules

- **Never edit `engine/`.** It is Flint's tree; changes go to Flint as a PR
  or an issue (https://github.com/chrischaps/Flint), then come here with
  `git subtree pull --prefix=engine flint-engine main --squash` (the
  `flint-engine` remote is `https://github.com/chrischaps/Flint.git`).
  After a pull: `flint check demos`, `flint examples --dir demos --check`,
  and play each demo once watching the log.
- **A demo is self-contained**: its scene, scripts, specs, particles, models
  and fonts sit in its folder. Only models and textures that two or more
  demos use go in `demos/models/` and `demos/textures/` (found by the asset
  search's walk up from the scene). A path in a scene or script is relative
  to the scene, or to this root when a script names a scene
  (`load_scene("demos/...")`, `get_current_scene()`).
- **Every demo has an entry in `demos/index.toml`** and a README saying
  what it is, how to play it, and what of the engine it leans on.
- Engine roadblocks a demo hits are filed as Flint issues, and the demo's
  README names their numbers.
- **Every demo plays on play.chaps.dev** as one scene of this repo
  (`games.toml` in chrischaps/play.chaps.dev, Flint#1803, Flint#1813),
  bundled with only what it reaches. So a scene or file a script loads is
  named as a whole path in a string, never built at run time, and a sound
  played by bare name (`"bell"`) needs its file named whole somewhere too
  (Flint#2182); the card's picture is
  `web/poster.jpg` beside the scene. Check with
  `flint bundle <scene> --list --dry-run` and `flint-player --bundle <pack>`.
  A new demo, or a change worth showing, needs a new pin there.
- Commit and push only when asked.
