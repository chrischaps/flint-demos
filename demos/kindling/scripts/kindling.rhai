// Kindling's director: the whole film, on game time.
//
// One script owns the shot list, the camera, the looks, the light and the
// living things, so the film is one function of total_time(): a capture
// with --frame-step draws the same frames every run, and
// `flint render --scripts --time T` shows any moment of it.
//
//   shot        from   look              the camera
//   plan         0.0   blueprint         straight down, orthographic, turning
//   sketch       7.0   graphite -> wash  walking in along the path, hand-held
//   wash        15.5   ink_wash          a slow low arc round the cold brazier
//   strike      20.5   watercolor (cut)  tight on the bowl; shaken; pulls back
//   flight      24.0   watercolor        flies the circle, between the stones
//   hands       33.0   three looks       three quick cuts, one hand each
//   real        36.0   none              walks with a keeper, the fire behind
//   crane       42.5   none -> graphite  up and out over the gate; to paper
//
// Rhai functions see no script-level variables, so every helper below is
// pure: the time and anything else it needs come in as arguments, and the
// shot list is a function too.

// ---------------------------------------------------------------------
//  The shot list
// ---------------------------------------------------------------------

fn t_sketch() { 7.0 }
fn t_wash()   { 15.5 }
fn t_strike() { 20.5 }
fn t_flight() { 24.0 }
fn t_hands()  { 33.0 }
fn t_real()   { 36.0 }
fn t_crane()  { 42.5 }
fn t_paper()  { 47.0 }      // the last look fade starts
fn t_end()    { 52.0 }

// Which shot is on screen: its number, in order
fn shot_at(t) {
    if t < t_sketch() { 0 }
    else if t < t_wash() { 1 }
    else if t < t_strike() { 2 }
    else if t < t_flight() { 3 }
    else if t < t_hands() { 4 }
    else if t < t_hands() + 1.0 { 5 }
    else if t < t_hands() + 2.0 { 6 }
    else if t < t_real() { 7 }
    else if t < t_crane() { 8 }
    else { 9 }
}

// ---------------------------------------------------------------------
//  Small maths
// ---------------------------------------------------------------------

fn pi() { 3.14159265 }

fn clamp01(x) {
    if x < 0.0 { 0.0 } else if x > 1.0 { 1.0 } else { x }
}

fn ease(x) {
    let t = clamp01(x);
    t * t * (3.0 - 2.0 * t)
}

fn lerp(a, b, k) { a + (b - a) * k }

fn lerp3(a, b, k) {
    [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)]
}

fn lerp4(a, b, k) {
    [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k), lerp(a[3], b[3], k)]
}

// 0 before `start`, easing to 1 over `len` seconds
fn ramp(t, start, len) { ease((t - start) / len) }

// A point on the circle: `angle` radians from +Z toward +X
fn ring(radius, height, angle) {
    [radius * sin(angle), height, radius * cos(angle)]
}

// A Catmull-Rom curve through `pts` ([x, y, z] each), u in 0..1
fn spline(pts, u) {
    let n = pts.len();
    let f = clamp01(u) * (n - 1).to_float();
    let i = f.floor().to_int();
    if i > n - 2 { i = n - 2; }
    let k = f - i.to_float();
    let p1 = pts[i];
    let p2 = pts[i + 1];
    let p0 = if i > 0 { pts[i - 1] } else { p1 };
    let p3 = if i + 2 < n { pts[i + 2] } else { p2 };
    let out = [0.0, 0.0, 0.0];
    for a in 0..3 {
        out[a] = 0.5 * (2.0 * p1[a]
            + (p2[a] - p0[a]) * k
            + (2.0 * p0[a] - 5.0 * p1[a] + 4.0 * p2[a] - p3[a]) * k * k
            + (3.0 * p1[a] - p0[a] - 3.0 * p2[a] + p3[a]) * k * k * k);
    }
    out
}

// A hand's unsteadiness: three sines an axis, never in step. Metres at amp 1.
fn wobble(t, freq, seed) {
    [
        sin(t * freq * 1.00 + seed) * 0.6 + sin(t * freq * 2.31 + seed * 1.7) * 0.3 + sin(t * freq * 4.73 + seed * 0.3) * 0.1,
        sin(t * freq * 1.13 + seed + 2.1) * 0.6 + sin(t * freq * 2.71 + seed * 2.3) * 0.3 + sin(t * freq * 5.19 + seed * 0.7) * 0.1,
        sin(t * freq * 0.91 + seed + 4.2) * 0.6 + sin(t * freq * 1.97 + seed * 1.1) * 0.3 + sin(t * freq * 4.11 + seed * 1.9) * 0.1
    ]
}

// ---------------------------------------------------------------------
//  The camera
// ---------------------------------------------------------------------

// Put the camera at `pos` looking at `at`, shaken by `amp` metres at `freq`.
// The target is shaken less than the eye and out of step with it, so a
// shake turns the view as well as moving it.
fn shoot(t, pos, at, fov, roll, amp, freq) {
    let s = wobble(t, freq, 0.0);
    let r = wobble(t, freq * 0.83, 9.4);
    set_camera_orthographic(false);
    set_camera_fov(fov);
    set_camera_roll(roll);
    set_camera_position(pos[0] + s[0] * amp, pos[1] + s[1] * amp, pos[2] + s[2] * amp);
    set_camera_target(at[0] + r[0] * amp * 1.6, at[1] + r[1] * amp * 1.6, at[2] + r[2] * amp * 1.6);
}

// Shot 0, the plan: straight down, no perspective, the page turning slowly
// and coming closer.
fn shot_plan(t) {
    let k = t / t_sketch();
    set_camera_orthographic(true);
    set_camera_ortho_height(lerp(21.0, 12.5, ease(k)));
    set_camera_roll(lerp(-0.42, 0.06, ease(k)));
    // A hair off vertical so "up" is north, with the gate at the top
    set_camera_position(0.0, 70.0, -1.0 - 3.0 * (1.0 - ease(k)));
    set_camera_target(0.0, 0.0, -1.0 - 3.0 * (1.0 - ease(k)) + 0.02);
}

// Shot 1, the sketch: walking in from the north along the path, past the
// cairns, and through the gate.
fn shot_sketch(t) {
    let k = (t - t_sketch()) / (t_wash() - t_sketch());
    let walk = [
        [0.9, 1.50, -31.0], [1.7, 1.55, -25.5], [-0.8, 1.60, -19.0],
        [0.3, 1.62, -13.6], [0.0, 1.66, -9.6], [0.0, 1.72, -6.2]
    ];
    // Slow to a stop under the lintel's far side
    let u = lerp(k, ease(k), 0.6);
    let pos = spline(walk, u);
    let ahead = spline(walk, u + 0.16);
    // Eyes on the path, then lifted to the tall stone and the sun behind it
    let lift = ramp(k, 0.45, 0.5);
    let at = lerp3([ahead[0], 1.5, ahead[2]], [0.0, 2.9, 7.0], lift);
    // Footfalls: a bob twice a second, and a hand that isn't a tripod
    let step = (t * 1.9 * 2.0 * pi()).sin();
    pos[1] += step * 0.022;
    pos[0] += (t * 1.9 * pi()).sin() * 0.018;
    shoot(t, pos, at, lerp(52.0, 46.0, ease(k)), (t * 1.9 * pi()).sin() * 0.006, 0.022, 2.1);
}

// Shot 2, the wash: low on the dais, a slow arc round the cold bowl, the
// tall stone and the sun beyond it.
fn shot_wash(t) {
    let k = (t - t_wash()) / (t_strike() - t_wash());
    let a = lerp(3.62, 2.86, ease(k));
    let pos = ring(lerp(3.3, 2.5, ease(k)), lerp(0.75, 0.95, k), a);
    shoot(t, pos, [0.0, lerp(1.35, 1.25, k), 0.0], lerp(40.0, 34.0, ease(k)), 0.0, 0.004, 1.3);
    set_dof(0.3);
    set_dof_focus(lerp(3.3, 2.5, ease(k)), 4.0);
}

// Shot 3, the strike: tight on the bowl as the sparks go up, the camera
// knocked about, then pulled back to see the stones answer.
fn shot_strike(t) {
    let s = t - t_strike();
    let k = ramp(s, 0.9, 2.6);
    let pos = lerp3([1.55, 1.78, -1.95], [3.2, 2.5, -6.4], k);
    let at = lerp3([0.0, 1.52, 0.0], [0.0, 2.1, 0.6], k);
    // The knock: hard, and gone in a second
    let knock = 0.11 * exp(-3.2 * s) + 0.006;
    shoot(t, pos, at, lerp(36.0, 50.0, k), 0.05 * exp(-2.5 * s) * (t * 23.0).sin(), knock, 15.0);
}

// Shot 4, the flight: once round the circle on the wing. Over the gate,
// down through a gap in the stones, behind the tall stone, in through
// another gap, and up in a spiral until it is the plan again, lit.
fn shot_flight(t) {
    let k = (t - t_flight()) / (t_hands() - t_flight());
    let d = pi() / 180.0;
    let way = [
        ring(11.5, 5.4, 180.0 * d), ring(10.0, 2.6, 222.0 * d), ring(7.0, 1.45, 250.0 * d),
        ring(5.7, 1.25, 294.0 * d), ring(7.0, 1.5, 339.0 * d), ring(10.6, 1.9, 380.0 * d),
        ring(9.2, 2.7, 425.0 * d), ring(7.0, 3.2, 470.0 * d), ring(4.2, 5.2, 512.0 * d),
        ring(2.2, 9.5, 560.0 * d)
    ];
    let u = lerp(k, ease(k), 0.35);
    let pos = spline(way, u);
    // Bank into the turn: how far the heading swings over the next stretch
    let p0 = spline(way, u - 0.02);
    let p1 = spline(way, u + 0.02);
    let p2 = spline(way, u + 0.06);
    let h0 = atan(p1[0] - p0[0], p1[2] - p0[2]);
    let h1 = atan(p2[0] - p1[0], p2[2] - p1[2]);
    let turn = h1 - h0;
    if turn > pi() { turn -= 2.0 * pi(); }
    if turn < -pi() { turn += 2.0 * pi(); }
    let bank = turn * 0.55;
    if bank > 0.3 { bank = 0.3; }
    if bank < -0.3 { bank = -0.3; }
    // Eyes on the fire, dropping to the bowl as the camera comes over it
    let at = [0.0, lerp(1.9, 0.9, ramp(k, 0.75, 0.25)), 0.0];
    shoot(t, pos, at, lerp(58.0, 50.0, k), bank, 0.012, 3.1);
}

// Shots 5-7, the hands: three quick looks at the lit circle, each drawn
// by an earlier hand.
fn shot_hands(t, shot, walked) {
    let s = t - t_hands() - (shot - 5).to_float();
    if shot == 5 {
        // The tall stone's spiral, close
        shoot(t, lerp3([1.5, 1.5, 3.3], [1.2, 1.7, 3.9], s), [0.0, 2.05, 6.7], 30.0, 0.0, 0.006, 2.0);
    } else if shot == 6 {
        // From the dais, up at a keeper going by
        let a = keeper_angle(walked, 2);
        shoot(t, ring(2.9, 0.62, a - 0.42 + s * 0.1), ring(4.4, 1.35, a), 42.0, -0.04, 0.008, 2.4);
    } else {
        // The gate from outside, the fire through it
        shoot(t, lerp3([-2.6, 0.55, -13.2], [-2.2, 0.6, -12.4], s), [0.2, 2.9, -8.6], 40.0, 0.05, 0.007, 2.2);
    }
}

// Shot 8, the real thing: walking round outside the stones, keeping pace
// with a keeper on a long lens, so the stones wipe across the frame between
// us. Hand-held; the eye is the keeper's, then the fire's.
fn shot_real(t, walked) {
    let k = (t - t_real()) / (t_crane() - t_real());
    let a = keeper_angle(walked, 0);
    let pos = ring(lerp(10.6, 9.8, k), 1.6, a + lerp(0.30, 0.20, k));
    let head = ring(4.4, 1.45, a + 0.05);
    let turn = ramp(k, 0.55, 0.3);
    let at = lerp3(head, [0.0, 1.7, 0.0], turn * 0.6);
    shoot(t, pos, at, 27.0, 0.0, 0.016, 1.7);
    // No depth of field here, though the shot wants a rack focus: set_dof
    // rings anything emissive in green (the runes, the flame; #1156)
}

// Shot 9, the crane: back out over the gate and up, until the circle is a
// light in the trees.
fn shot_crane(t) {
    let k = ease((t - t_crane()) / (t_end() - 1.5 - t_crane()));
    let way = [
        [0.0, 2.3, -3.4], [0.3, 5.3, -9.8], [0.9, 10.5, -20.0],
        [1.2, 19.0, -33.0], [1.4, 27.0, -46.0]
    ];
    shoot(t, spline(way, k), [0.0, lerp(1.6, 3.2, k), 0.0], lerp(46.0, 38.0, k), 0.0, 0.004, 1.1);
}

// ---------------------------------------------------------------------
//  The light: from the last hour to night
// ---------------------------------------------------------------------

// How far into the night it is, 0..1. It slips under the ink wash, which
// has no colour to show it, and falls the rest of the way after the strike.
fn night_at(t) {
    let n = 0.3 * ramp(t, 13.0, 7.5) + 0.7 * ramp(t, t_strike(), 5.5);
    // And at the end the page is drawn by daylight again: a sketch of the
    // dark is all hatching
    n * (1.0 - ramp(t, t_paper(), 3.2))
}

fn light_world(t, sun, fill, sky) {
    let n = night_at(t);
    set_field(sun, "light", "intensity", lerp(3.0, 0.16, n));
    set_field(sun, "light", "color", lerp3([1.0, 0.74, 0.50], [0.50, 0.60, 0.95], n));
    set_field(fill, "light", "intensity", lerp(0.5, 0.2, n));
    set_field(sky, "sky", "zenith_color", lerp4([0.10, 0.20, 0.44, 1.0], [0.010, 0.016, 0.05, 1.0], n));
    set_field(sky, "sky", "horizon_color", lerp4([0.95, 0.62, 0.40, 1.0], [0.07, 0.08, 0.19, 1.0], n));
    set_field(sky, "sky", "haze_color", lerp4([1.0, 0.66, 0.42, 0.8], [0.08, 0.09, 0.21, 0.3], n));
    set_field(sky, "sky", "cloud_tint", lerp4([1.0, 0.78, 0.66, 0.85], [0.16, 0.18, 0.30, 0.55], n));
    set_field(sky, "sky", "sun_glow", lerp(1.8, 0.5, n));
    set_field(sky, "sky", "star_opacity", ease(n * 1.25 - 0.25));
    set_field(sky, "sky", "ambient_sky", lerp4([0.30, 0.36, 0.50, 1.0], [0.045, 0.06, 0.12, 1.0], n));
    set_field(sky, "sky", "ambient_ground", lerp4([0.12, 0.09, 0.08, 1.0], [0.02, 0.02, 0.03, 1.0], n));
    // The fog is the horizon's colour, so the ground goes into the sky
    // (only once there is colour to see: the sketch and the wash keep their
    // looks' own paper-coloured distance)
    if t >= t_strike() {
        let fog = lerp3([0.88, 0.62, 0.44], [0.085, 0.095, 0.21], n);
        set_fog_color(fog[0], fog[1], fog[2]);
        set_fog_density(lerp(0.011, 0.02, n));
    }
}

// The fire's light: nothing, then the strike's flash, then a flame that
// never burns the same twice.
fn light_fire(t, glow) {
    let s = t - t_strike();
    if s < 0.0 {
        set_field(glow, "light", "intensity", 0.0);
        return;
    }
    let flicker = 1.0 + sin(t * 9.1) * 0.10 + sin(t * 17.3 + 1.0) * 0.07 + sin(t * 31.0 + 2.2) * 0.04
        - sin(t * 1.3) * sin(t * 0.7) * 0.08;
    let level = 26.0 * ramp(s, 0.0, 1.6) + 60.0 * exp(-5.0 * s);
    set_field(glow, "light", "intensity", level * flicker);
    set_field(glow, "light", "color", [1.0, 0.50 + sin(t * 3.9) * 0.04, 0.17 + sin(t * 6.1) * 0.03]);
    set_position(glow, sin(t * 7.3) * 0.05, 2.0 + sin(t * 11.1) * 0.06, sin(t * 5.9 + 1.0) * 0.05);
}

// A carved thing answering the fire: dark, then a flare, then its glow
fn answer(id, material, t, at, strength) {
    let s = t - at;
    if s < 0.0 {
        set_material_emissive(id, material, 0.0, 0.0, 0.0, 0.0);
        return;
    }
    let breath = 1.0 + sin(t * 1.7 + at * 3.0) * 0.12;
    let level = strength * (ramp(s, 0.0, 0.9) + 1.6 * exp(-3.0 * s)) * breath;
    // Deep orange: brighter or yellower and the tonemapper turns it lime
    set_material_emissive(id, material, 1.0, 0.36, 0.08, level);
}

// ---------------------------------------------------------------------
//  The keepers
// ---------------------------------------------------------------------

// How far round the fire the keepers have walked (radians): still until
// a little after the strike, then easing up to a walking pace.
// Where keeper `i` of the five stands on the ring, having walked `walked`
fn keeper_angle(walked, i) {
    walked + 2.0 * pi() * (i.to_float() + 0.75) / 5.0
}

fn keeper_walk(t) {
    let s = t - t_strike() - 2.0;
    let pace = 0.25;
    if s < 0.0 { 0.0 }
    else if s < 3.0 { pace * s * s / 6.0 }
    else { pace * (1.5 + (s - 3.0)) }
}

// ---------------------------------------------------------------------
//  State, and the frame
// ---------------------------------------------------------------------

let sun = -1;
let fill = -1;
let sky = -1;
let glow = -1;
let fire = -1;
let motes = -1;
let brazier = -1;
let dais = -1;
let gate = -1;
let stones = [];
let keepers = [];
let cairns = [];
let last_shot = -1;
let struck = false;
let motes_on = false;
let paper = false;

fn on_init() {
    sun = get_entity("sun");
    fill = get_entity("fill");
    sky = get_entity("sky");
    glow = get_entity("fire_glow");
    fire = get_entity("fire");
    motes = get_entity("motes");
    brazier = get_entity("brazier");
    dais = get_entity("dais");
    gate = get_entity("gate");
    for n in ["stone_a", "stone_b", "stone_g", "stone_c", "stone_f", "stone_d", "stone_e"] {
        stones.push(get_entity(n));       // in the order the fire's light reaches them
    }
    for n in ["keeper_a", "keeper_b", "keeper_c", "keeper_d", "keeper_e"] {
        keepers.push(get_entity(n));
    }
    for n in ["cairn_a", "cairn_b", "cairn_c"] {
        cairns.push(get_entity(n));
    }
    // The keepers' outlines feather: seen through, not solid
    tune_living(#{ species: "kindling_keeper", softness: 0.55 });
}

fn on_update() {
    let t = total_time();
    let shot = shot_at(t);
    let walked = keeper_walk(t);

    // --- One-shot changes, each on the frame its shot starts ---
    if shot != last_shot {
        last_shot = shot;
        if shot == 0 { set_look("blueprint"); }
        if shot == 1 { set_look("graphite"); }
        if shot == 3 { set_look("watercolor"); }
        if shot == 5 { set_look("graphite"); }
        if shot == 6 { set_look("ink_wash"); }
        if shot == 7 { set_look("coloured_pencil"); }
        if shot == 8 { clear_look(); }
    }
    // Through the gate the sketch takes ink
    if shot == 1 && t >= t_wash() - 3.2 && get_look() == "graphite" {
        set_look("ink_wash", 2.6);
    }
    if !struck && t >= t_strike() {
        struck = true;
        play_effect("kindling_strike", 0.0, 1.5, 0.0);
        start_emitter(fire);
        // Everything living wakes
        set_wooze(#{ amplitude: 1.0 }, 3.0);
    }
    if !motes_on && t >= t_strike() + 3.0 {
        motes_on = true;
        start_emitter(motes);
    }
    if !paper && t >= t_paper() {
        paper = true;
        set_look("graphite", 3.6);
        set_wooze(#{ amplitude: 0.3 }, 4.0);
    }

    // --- The world ---
    light_world(t, sun, fill, sky);
    light_fire(t, glow);
    answer(brazier, "coals", t, t_strike(), 5.0);
    answer(dais, "rune", t, t_strike() + 0.35, 2.4);
    for i in 0..stones.len() {
        answer(stones[i], "rune", t, t_strike() + 0.8 + 0.28 * i.to_float(), 2.6);
    }
    answer(gate, "rune", t, t_strike() + 2.9, 2.6);

    for i in 0..keepers.len() {
        let a = keeper_angle(walked, i);
        // A slow weave in and out as they go
        let r = 4.4 + sin(walked * 3.0 + i.to_float() * 1.9) * 0.22;
        set_position(keepers[i], r * sin(a), 0.0, r * cos(a));
        set_rotation(keepers[i], 0.0, a * 180.0 / pi() + 180.0, 0.0);
    }

    // --- The camera ---
    if shot == 0 { shot_plan(t); }
    else if shot == 1 { shot_sketch(t); }
    else if shot == 2 { shot_wash(t); }
    else if shot == 3 { shot_strike(t); }
    else if shot == 4 { shot_flight(t); }
    else if shot < 8 { shot_hands(t, shot, walked); }
    else if shot == 8 { shot_real(t, walked); }
    else { shot_crane(t); }

    // --- The strike on the lens: a flash, a smear, colour splitting ---
    let s = t - t_strike();
    if s >= 0.0 && s < 1.6 {
        set_exposure(1.2 + 2.6 * exp(-7.0 * s));
        set_chromatic_aberration(0.9 * exp(-3.5 * s));
        set_radial_blur(0.5 * exp(-4.5 * s));
    }
}

// ---------------------------------------------------------------------
//  The frame's edges: bars, the hand's name, the cards
// ---------------------------------------------------------------------

fn look_name(shot, t) {
    if shot == 0 { "the plan  ·  blueprint" }
    else if shot == 1 { if t < t_wash() - 2.0 { "the sketch  ·  graphite" } else { "the wash  ·  ink" } }
    else if shot == 2 { "the wash  ·  ink" }
    else if shot == 3 || shot == 4 { "the colour  ·  watercolor" }
    else if shot == 5 { "graphite" }
    else if shot == 6 { "ink" }
    else if shot == 7 { "coloured pencil" }
    else if shot == 8 { "the thing itself" }
    else if t < t_paper() + 1.5 { "the thing itself" }
    else { "and back to paper" }
}

fn on_draw_ui() {
    let t = total_time();
    let w = screen_width();
    let h = screen_height();
    let shot = shot_at(t);

    // 2.39:1 bars, where the frame is wider than tall
    let bar = (h - w / 2.39) * 0.5;
    if bar < 0.0 { bar = 0.0; }
    if bar > 0.0 {
        draw_rect(0.0, 0.0, w, bar, #{ color: [0.0, 0.0, 0.0, 1.0], layer: 5 });
        draw_rect(0.0, h - bar, w, bar, #{ color: [0.0, 0.0, 0.0, 1.0], layer: 5 });
    }

    // The hand's name, in the lower bar
    let fade = 1.0;
    if t > t_end() - 2.6 { fade = 1.0 - ramp(t, t_end() - 2.6, 0.8); }
    let size = 13.0;
    let y = if bar > size + 8.0 { h - bar * 0.5 - size * 0.6 } else { h - 30.0 };
    draw_text(28.0, y, look_name(shot, t), size, #{ color: [0.86, 0.82, 0.74, 0.7 * fade], layer: 6, spacing: 1.5 });

    // The title, over the plan
    let title = ramp(t, 0.8, 1.2) * (1.0 - ramp(t, 4.6, 1.2));
    if title > 0.0 {
        draw_text(w * 0.5, h * 0.5 - 34.0, "K I N D L I N G", 46.0,
            #{ color: [0.94, 0.96, 1.0, title], align: "center", layer: 6, shadow: [0.0, 2.0, 0.0, 0.05, 0.2, 0.6 * title] });
        draw_text(w * 0.5, h * 0.5 + 30.0, "a place, drawn until it is there", 16.0,
            #{ color: [0.94, 0.96, 1.0, title * 0.8], align: "center", layer: 6 });
    }

    // The end: the page takes the frame, and says what it was
    let page = ramp(t, t_end() - 2.2, 1.4);
    if page > 0.0 {
        draw_rect(0.0, 0.0, w, h, #{ color: [0.93, 0.90, 0.84, page], layer: 7 });
        let ink = ramp(t, t_end() - 1.3, 0.9);
        draw_text(w * 0.5, h * 0.5 - 30.0, "K I N D L I N G", 40.0,
            #{ color: [0.16, 0.14, 0.13, ink], align: "center", layer: 8 });
        draw_text(w * 0.5, h * 0.5 + 28.0, "every frame drawn live by Flint", 15.0,
            #{ color: [0.16, 0.14, 0.13, ink * 0.75], align: "center", layer: 8 });
    }
}
