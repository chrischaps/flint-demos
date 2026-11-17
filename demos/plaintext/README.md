# Plaintext

A 52-second film that plays itself. A roof garden above a city, at night, in
the rain; an old terminal left on under an awning. It wakes, and the things
nearest it turn to text, then the roof, then the city. The film falls off the
edge into what the world is written in, and at the bottom of it is this
scene's own file. One number in it is retyped, the sun's, and the world is
drawn again from the sky down. It is morning.

It is also true. A Flint scene is a text file, the sun is the three numbers
at `[entities.sun.light]`, and the line the film retypes
(`direction = [0.96, -0.24, 0.30]` to `0.12`) is the value the director then
eases the light to.

```bash
flint play demos/plaintext/plaintext.scene.toml
```

## The shots

| From | Shot | The picture | The camera |
|---|---|---|---|
| 0.0 s | night | as rendered | up the south wall past lit windows, over the parapet |
| 6.5 s | the garden | as rendered | hand-held, from the beds past the plum to the bench |
| 13.0 s | the wake | props dissolve into text, nearest the screen first | tight on the screen, then backing off and up |
| 19.5 s | the page | the whole frame, opened through an iris | cut: high and wide, circling the roof; a knock |
| 24.0 s | the fall | white ink turns green; code rains through tears; a wire grid under it | off the south edge, down the wall, east along the street, banking north, up the east face |
| 34.0 s | the edit | text, and the scene file on the terminal's glass | cut: still, on the screen |
| 39.5 s | daybreak | wiped back to the rendered picture from the sky down | cut: low among the beds, on the line that puts the sun in the neon ring |
| 46.5 s | morning | as rendered | cut: an arc round the terminal, the plum's shadow on it |

## What is made by hand and what is grown

- **By hand, in Blender** (`tools/make_props.py` writes `models/*.glb`): the
  roof deck and the building under it, the stair hut, water tower, antenna,
  skylight, condensers and vent, the bench and awning, the terminal, the
  planters and pots, the neon sun, the festoons, the chair and clutter, and
  four towers. No textures: flat materials, and the director lights `screen`,
  `neon_disc`, `neon_rays` and `beacon` by name.
- **Grown** (`specs/*.procgen.toml`): the plum and the potted shrubs, which
  are living props (`tree_v1`), and the street's texture (`texture_v1`).
- **Laid out by code** (`tools/lay_out.py`): the city, 93 towers on a street
  grid, each one of the four models turned, stretched and seeded; the sixteen
  cars the director drives; and `mask.png`, where grass grows in the raised
  beds.
- **Particles** (`particles/*.particles.toml`): the rain, which the director
  carries with the camera, the vent's steam, and the plum's petals at dawn.

## How the text is done

All of it is the built-in `ascii` style, driven from `scripts/plaintext.rhai`:

- **One thing at a time**: each prop has its own `ascii` style with
  `transition = "dissolve"`, and the director eases its `blend` in turn
  (`set_entity_style`, `tween_style_param`).
- **The page**: the scene's table goes from `scope = "entities"` to
  `"screen"` behind a `reveal_shape = "iris"` reveal (`tween_post_style_param`).
- **The fall**: the ink is `color = "tint"`, eased from white to phosphor
  green; the `matrix` style rains through `set_tear`'s patches; `tron` comes
  in by its `blend` on the climb. The scene's `ascii` table has `order = 0.2`,
  so the rain and the wire draw over the text and not under it.
- **Daybreak**: the same reveal run backwards as a `wipe` at 270 degrees, so
  the text drains off the bottom of the frame.

## Capturing it

Everything is on game time, so a stepped capture draws the same frames every
run:

```bash
flint-player demos/plaintext/plaintext.scene.toml --frame-step 0.0166667 \
  --screenshot out/frame.png --screenshot-every 0.0166667 --exit-after 52
flint render demos/plaintext/plaintext.scene.toml --scripts --time 22 -o page.png
```

`flint render` stills are for checking a moment, not for the film: a headless
capture draws no HUD (no bars, no typing on the glass) and no world text (the
labels on things during the page and the fall).

## Engine caveats

- The film opens on black, and for its first 0.2 s every style it will cut to
  is drawn once under that black, so no later cut pays for a pipeline (#1159).
- The text on the terminal's glass is set one character at a time in fixed
  cells, because a script can't name a monospace face (#1179).
- Daybreak is a wipe because a reveal can't be inverted to open the plain
  picture from the sun (#1180).
- The wire is kept off the street: `tron` floods a ground plane seen at a
  grazing angle (#1181).
- The prompt on the glass is a billboard: `draw_world_text` with `facing`
  drew nothing here (#1182).
