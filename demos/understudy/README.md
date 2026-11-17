# Understudy

A short film in one loop, 28 seconds. A wooden drawing mannequin waits in a
clearing at dusk beside an easel whose page is blank. It walks to the page,
the picture tears open there, and it crosses into a world drawn in pencil,
where it moves on twos as the lines do. Then the live world is pulled back
over it, and an inset keeps a little of the drawing.

```bash
flint play demos/understudy/understudy.scene.toml
```

The beats are the director's (`scripts/understudy.rhai`); the comic panels'
ink, the captions and the sound lettering are the HUD's
(`scripts/understudy_hud.rhai`). The figure is 23 spheres, and the lettering
is Patrick Hand (`fonts/`, SIL Open Font License).

How it is made, beat by beat, is the book's guide
[A Live Scene Pulled into a Drawing](../../engine/docs/book/src/guides/a-live-scene-pulled-into-a-drawing.md):
the rotoscope look, `motion_hold`, the torn-paper reveal, comic panels and
the pencil's drawn-on transition.

It lived in Flint's `examples/` until 2026-11-17.
