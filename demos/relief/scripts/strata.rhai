// The strata: Relief's recipe cut after each height layer, one scene each.
//
// Which stratum a scene is comes from its file name (strata/3_region...);
// this script reads that stratum's spec itself with load_data, so the words
// on screen are the recipe's own keys.
// Left and right load the next scene (the terrain is cleared and built
// again each time); Escape or R goes back to the island.

fn pi() { 3.14159265 }

// What each step does, in a line
fn gloss(op, layer) {
    if op == "noise" {
        if layer.blend == "multiply" { return "a slow swell multiplied in: the mountains gather, the rest sinks under the sea"; }
        if layer.blend == "max" { return "ridged noise kept where it rises above the hills: the spine"; }
        return "fractal noise added: the bones of the land";
    }
    if op == "falloff" { return "an island falloff: the land kept whole in the middle, sunk to the sea floor at the border"; }
    if op == "flatten" { return "everything under the level pulled toward it: the sea floor laid flat"; }
    if op == "erosion" {
        if layer.kind == "hydraulic" { return "a droplet of rain for every texel runs downhill, carrying earth: the gullies"; }
        return "slopes steeper than the talus angle slump: the scree settles";
    }
    op
}

// The strata in order, as tools/strata.py names them
fn names() { ["1_perlin", "2_ridged", "3_region", "4_island", "5_flatten", "6_hydraulic", "7_thermal"] }
// Their scenes, written out whole: `flint bundle` packs a scene a script
// names in a string, and a path built at run time is out of its sight, so
// the web build would have no strata past the first
fn scenes() {
    [
        "demos/relief/strata/1_perlin.scene.toml",
        "demos/relief/strata/2_ridged.scene.toml",
        "demos/relief/strata/3_region.scene.toml",
        "demos/relief/strata/4_island.scene.toml",
        "demos/relief/strata/5_flatten.scene.toml",
        "demos/relief/strata/6_hydraulic.scene.toml",
        "demos/relief/strata/7_thermal.scene.toml",
    ]
}

fn describe(layer) {
    let skip = ["op"];
    let parts = [];
    for k in layer.keys() {
        if !skip.contains(k) { parts.push(`${k} = ${layer[k]}`); }
    }
    parts.sort();
    parts
}

let me = #{};
let spec = #{};
let captions = true;

fn on_init() {
    let here = get_current_scene();
    let all = names();
    let n = all.len();
    let i = 0;
    for k in 0..n { if here.contains(all[k]) { i = k; } }
    me = #{
        index: i + 1,
        count: n,
        next: scenes()[(i + 1) % n],
        prev: scenes()[(i + n - 1) % n],
    };
    spec = load_data(`demos/relief/strata/${all[i]}.terrain.toml`);
}

fn on_update() {
    let t = total_time();
    // A slow high turn over the island
    let ang = (215.0 + t * 4.0) * pi() / 180.0;
    set_camera_position(10.0 + 250.0 * sin(ang), 175.0, 5.0 + 250.0 * cos(ang));
    set_camera_target(10.0, -5.0, 5.0);

    let e = expression();
    if e.contains("captions") { captions = e.captions; }
    if is_action_just_pressed("captions") { captions = !captions; }
    if is_action_just_pressed("next_station") { load_scene(me.next); }
    if is_action_just_pressed("prev_station") { load_scene(me.prev); }
    if is_action_just_pressed("back") || is_action_just_pressed("recipe") {
        load_scene("demos/relief/relief.scene.toml");
    }
}

fn on_draw_ui() {
    if !captions || spec == () { return; }
    let w = screen_width();
    let h = screen_height();
    let ink = [0.97, 0.95, 0.90];
    let layers = spec.height_layers;
    let i = me.index - 1;

    draw_text(32.0, 26.0, "R E L I E F  ·  the recipe", 15.0, #{ color: [ink[0], ink[1], ink[2], 0.85], layer: 6,
        shadow: [0.0, 1.0, 0.0, 0.0, 0.0, 0.45] });
    draw_text(32.0, 46.0, "relief.terrain.toml, baked after each of its height layers", 11.0,
        #{ color: [ink[0], ink[1], ink[2], 0.6], layer: 6, shadow: [0.0, 1.0, 0.0, 0.0, 0.0, 0.4] });

    // The recipe so far, the newest layer lit
    let y = 86.0;
    for k in 0..me.count {
        let done = k <= i;
        let a = if k == i { 1.0 } else if done { 0.6 } else { 0.25 };
        let label = if k < layers.len() {
            let l = layers[k];
            let what = if l.op == "erosion" { `${l.op} ${l.kind}` } else if l.op == "noise" { `${l.op} ${l.noise_type} (${l.blend})` } else if l.op == "falloff" { `${l.op} ${l.shape}` } else { `${l.op} ${l.mode}` };
            `${k + 1}  ${what}`
        } else { `${k + 1}` };
        let c = if k == i { [0.95, 0.78, 0.52] } else { ink };
        draw_text(34.0, y, label, 13.0, #{ color: [c[0], c[1], c[2], a], font: "monospace", layer: 6,
            shadow: [0.0, 1.0, 0.0, 0.0, 0.0, 0.5] });
        y += 19.0;
    }

    // The newest layer, as the spec writes it
    let l = layers[i];
    let lines = describe(l);
    let panel_h = 64.0 + 18.0 * lines.len().to_float();
    let y0 = h - panel_h - 40.0;
    draw_rect(0.0, y0 - 18.0, w * 0.6, panel_h + 58.0, #{ color: [0.02, 0.03, 0.04, 0.42], rounding: [0.0, 18.0, 0.0, 0.0], layer: 4 });
    draw_text(34.0, y0, `stratum ${me.index} of ${me.count}`, 11.0, #{ color: [0.95, 0.78, 0.52, 0.9], layer: 6, spacing: 1.5 });
    draw_text(34.0, y0 + 16.0, gloss(l.op, l), 17.0, #{ color: [ink[0], ink[1], ink[2], 1.0], layer: 6 });
    let yy = y0 + 46.0;
    draw_text(34.0, yy, "[[height_layers]]", 12.0, #{ color: [0.95, 0.86, 0.70, 0.9], font: "monospace", layer: 6 });
    yy += 18.0;
    draw_text(34.0, yy, `op = "${l.op}"`, 12.0, #{ color: [ink[0], ink[1], ink[2], 0.85], font: "monospace", layer: 6 });
    for line in lines {
        yy += 18.0;
        draw_text(34.0, yy, line, 12.0, #{ color: [ink[0], ink[1], ink[2], 0.85], font: "monospace", layer: 6 });
    }

    draw_text(w - 34.0, h - 30.0, "← →  strata  ·  Esc  back to the island  ·  H words", 11.0,
        #{ color: [ink[0], ink[1], ink[2], 0.55], align: "right", layer: 6, shadow: [0.0, 1.0, 0.0, 0.0, 0.0, 0.4] });
}
