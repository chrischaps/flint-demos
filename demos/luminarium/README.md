# The Luminarium

A hall of light, built for Flint's Phase 3 renderer: Cook-Torrance PBR on
stone, wood and tile, two glTF lanterns in the cloisters, a row of figures
on an idle loop, directional, point and spot lights in many colours, and
cascaded shadows. Walk it with WASD and the mouse.

```bash
flint play demos/luminarium/luminarium.scene.toml
flint render demos/luminarium/luminarium.scene.toml -o luminarium.png --distance 40 --yaw 25 --pitch 20 --shadows
```

A bare `flint render` stands behind the pews and looks down the nave to the
altar.

It lived in Flint's `examples/` as `phase3_showcase.scene.toml` until
2026-11-17.
