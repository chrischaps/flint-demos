# Kindling

A film that plays itself, about 52 seconds long. A ring of standing stones in
an autumn clearing is drawn as a plan, then a sketch, then a wash of ink. A
flint is struck, colour arrives with the fire, and the place is there, at
night, as Flint renders it. Then it goes back to paper.

```bash
flint play demos/kindling/kindling.scene.toml
```

Nothing is driven by hand. `scripts/kindling.rhai` is the director: the shot
list, the camera, the looks, the light, the keepers' walk and the frame's
bars and titles, all a function of `total_time()`.

## The shots

| From | Shot | Look | Camera |
|---|---|---|---|
| 0.0 | the plan | `blueprint` | orthographic, straight down, turning and closing in |
| 7.0 | the sketch | `graphite`, fading to `ink_wash` through the gate | hand-held walk in along the path |
| 15.5 | the wash | `ink_wash` | a low slow arc round the cold brazier, the sun behind it |
| 20.5 | the strike | `watercolor`, on a cut | tight on the bowl, knocked about, pulling back as the runes answer |
| 24.0 | the flight | `watercolor` | banking once round the circle, through two gaps in the stones, up to a lit plan |
| 33.0 | the hands | `graphite`, `ink_wash`, `coloured_pencil` | three one-second cuts |
| 36.0 | the thing itself | none | long lens from outside the ring, pacing a keeper, stones wiping past |
| 42.5 | the crane | none, fading to `graphite` | up and out over the gate; the page takes the frame |

Looks change three ways: on a cut (`set_look(name)`), by a cross-fade
(`set_look(name, seconds)`), and off (`clear_look()`). The strike adds an
exposure flash, chromatic aberration and radial blur for a second and a half.
The light goes from the last hour to night while the picture has no colour to
show it, and comes back to day under the last sketch, because a pencil drawing
of the dark is all hatching.

## What is made by hand and what is grown

- `models/*.glb`: the stones, the gate, the dais, the brazier and the cairns,
  modelled in Blender by `tools/make_props.py` (no textures; `rune` and `coals`
  are materials the director lights with `set_material_emissive`).
  `props_check.scene.toml` lines them up.
- `specs/*.procgen.toml`: three tree species and the keepers (`form_v1`), all
  living props, and the floor's texture. The 20 trees nearest the circle live;
  the 58 behind them are the same specs grown once.
- `particles/*.particles.toml`: the fire, the strike, the motes.
- `mask.png` and the trees in the scene file: `python tools/lay_out.py`.

## Capturing it

The film runs on game time, so a stepped capture draws the same frames every run:

```bash
flint-player demos/kindling/kindling.scene.toml --frame-step 0.0166667 \
  --screenshot out/frame.png --screenshot-every 0.0166667 --exit-after 52.5
flint render demos/kindling/kindling.scene.toml --scripts --time 21,30,45 -o still.png
```

Two things a still from `flint render` gets wrong, both the engine's: it draws
no bars or titles (the HUD isn't drawn headless), and a moment inside a look
cross-fade (12.3 to 14.9 s, 47 to 50.6 s) shows the scene's authored look
instead of the fade (#1157). The player is right in both.

Judge the living props by the `[living]` lines `--exit-after` prints, not by
fps: this scene ends every frame with full rings, at real time and in a
stepped capture. With all 32 near trees living it did not (a third of the
frames were missing a pose), which is why only the nearest 20 are.

## What the engine didn't have

- Depth of field rings anything emissive in green (#1156), so the tracking
  shot has no rack focus.
- The camera's path, banking and 3D shake are written out in the script
  (#1158).
- A cut to a look builds its styles on that frame (#1159).
