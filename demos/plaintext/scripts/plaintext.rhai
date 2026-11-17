// Plaintext's director: the whole film, on game time.
//
// One script owns the shot list, the camera, the text the world turns into
// and the light, so the film is one function of total_time(): a capture with
// --frame-step draws the same frames every run, and
// `flint render --scripts --time T` shows any moment of it.
//
//   shot       from   the picture                   the camera
//   night       0.0   as rendered                   up the south wall, over the parapet
//   garden      6.5   as rendered                   hand-held, across the garden
//   wake       13.0   props turn to text, in turn   tight on the screen; backs away
//   page       19.5   the frame, through an iris    high and wide, circling the roof
//   fall       24.0   green; code rains; wire       off the edge, down, along the street, up
//   edit       34.0   text; one line retyped        still, on the screen
//   dawn       39.5   wiped back from the east      low, the sun through the neon ring
//   morning    46.5   as rendered                   an arc round the terminal
//
// Rhai functions see no script-level variables, so every helper below is
// pure: the time and anything else it needs come in as arguments, and the
// shot list is a function too.

// ---------------------------------------------------------------------
//  The shot list
// ---------------------------------------------------------------------

fn t_garden()  { 6.5 }
fn t_wake()    { 13.0 }
fn t_page()    { 19.5 }
fn t_fall()    { 24.0 }
fn t_edit()    { 34.0 }
fn t_dawn()    { 39.5 }
fn t_morning() { 46.5 }
fn t_end()     { 52.0 }

fn t_boot()    { 10.6 }     // the terminal's screen comes on
fn t_save()    { 39.1 }     // the edit is written

// Which shot is on screen: its number, in order
fn shot_at(t) {
    if t < t_garden() { 0 }
    else if t < t_wake() { 1 }
    else if t < t_page() { 2 }
    else if t < t_fall() { 3 }
    else if t < t_edit() { 4 }
    else if t < t_dawn() { 5 }
    else if t < t_morning() { 6 }
    else { 7 }
}

// ---------------------------------------------------------------------
//  Places (the scene file's, said once here)
// ---------------------------------------------------------------------

fn screen_at() { [-7.89, 1.15, 0.6] }       // the middle of the terminal's glass; it faces +X
fn ring_at()   { [10.2, 2.9, 0.4] }          // the middle of the neon sun's ring
fn plum_at()   { [2.4, 3.3, 0.9] }           // the plum's crown

// The sun, as the scene file has it and as the film leaves it. Only the
// middle number changes.
fn sun_night() { -0.24 }
fn sun_day()   { 0.12 }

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

// 0 outside [a, b], up to 1 over `len` seconds inside each end
fn hump(t, a, b, len) {
    if t < a || t > b { return 0.0; }
    ease(((t - a) / len).min((b - t) / len))
}

// A point round the roof's middle: `angle` radians from +Z toward +X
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

// A cheap hash of a number to 0..1: for flicker that is the same every run
fn hash(x) {
    let v = sin(x * 127.1 + 311.7) * 43758.5453;
    v - v.floor()
}

// ---------------------------------------------------------------------
//  The camera
// ---------------------------------------------------------------------

// Put the camera at `pos` looking at `at`, shaken by `amp` metres at `freq`.
// The target is shaken less than the eye and out of step with it, so a
// shake turns the view as well as moving it. Returns where it stands.
fn shoot(t, pos, at, fov, roll, amp, freq) {
    let s = wobble(t, freq, 0.0);
    let r = wobble(t, freq * 0.83, 9.4);
    set_camera_orthographic(false);
    set_camera_fov(fov);
    set_camera_roll(roll);
    set_camera_position(pos[0] + s[0] * amp, pos[1] + s[1] * amp, pos[2] + s[2] * amp);
    set_camera_target(at[0] + r[0] * amp * 1.6, at[1] + r[1] * amp * 1.6, at[2] + r[2] * amp * 1.6);
    pos
}

// Shot 0, night: up the building's south wall, past its lit windows, and
// over the parapet into the garden.
fn shot_night(t) {
    let k = t / t_garden();
    let e = ease(k);
    let pos = [lerp(-4.5, -2.0, k), lerp(-13.0, 3.3, e), lerp(19.0, 13.0, e)];
    // Eyes on the wall going by, then let down onto the roof
    let over = ramp(k, 0.5, 0.45);
    let at = lerp3([pos[0] + 2.5, pos[1] + 2.2, 9.0], [-2.5, 1.0, 0.0], over);
    shoot(t, pos, at, lerp(40.0, 46.0, e), 0.0, 0.03, 0.9)
}

// Shot 1, the garden: someone walking, from the south beds past the plum
// to the bench under the awning.
fn shot_garden(t) {
    let k = (t - t_garden()) / (t_wake() - t_garden());
    let walk = [
        [5.5, 1.65, 6.0], [3.4, 1.60, 4.6], [0.8, 1.55, 3.4],
        [-2.4, 1.50, 2.7], [-4.6, 1.42, 1.7], [-5.7, 1.36, 1.0]
    ];
    let u = lerp(k, ease(k), 0.6);
    let pos = spline(walk, u);
    // Up into the plum, then down to the thing that has lit up
    let at = lerp3(plum_at(), screen_at(), ramp(k, 0.2, 0.45));
    let step = (t * 1.9 * 2.0 * pi()).sin() * (1.0 - ramp(k, 0.8, 0.2));
    pos[1] += step * 0.02;
    pos[0] += (t * 1.9 * pi()).sin() * 0.016;
    shoot(t, pos, at, lerp(50.0, 44.0, ease(k)), (t * 1.9 * pi()).sin() * 0.006, 0.02, 2.1)
}

// Shot 2, the wake: tight on the screen, then backing off and up as the
// things round it stop being things.
fn shot_wake(t) {
    let s = t - t_wake();
    let k = s / (t_page() - t_wake());
    let back = [
        [-6.55, 1.22, 0.95], [-6.2, 1.26, 1.3], [-5.0, 1.6, 2.6],
        [-2.6, 2.3, 4.6], [0.6, 3.2, 6.4]
    ];
    let u = ease(ramp(k, 0.12, 0.88));
    let pos = spline(back, u);
    let at = lerp3(screen_at(), [-2.0, 1.3, -0.6], ease(u));
    shoot(t, pos, at, lerp(33.0, 48.0, u), 0.0, 0.006 + 0.01 * u, 1.6)
}

// Shot 3, the page: outside the building, high, turning slowly round the
// roof while the iris takes the frame.
fn shot_page(t) {
    let k = (t - t_page()) / (t_fall() - t_page());
    let pos = ring(lerp(19.0, 21.0, k), lerp(8.5, 12.0, ease(k)), lerp(0.95, 0.25, k));
    let knock = 0.09 * exp(-3.0 * (t - t_page())) + 0.012;
    shoot(t, pos, [-1.0, lerp(1.2, 0.2, k), 0.0], lerp(46.0, 52.0, k), 0.0, knock, 2.6)
}

// Shot 4, the fall: tips off the south edge, drops down the wall to the
// street, flies it east, turns north at the corner and climbs the east face
// back to the roof. One curve; each stretch takes the same time, so the
// long ones (the drop, the climb) are the fast ones.
fn shot_fall(t) {
    let k = (t - t_fall()) / (t_edit() - t_fall());
    let way = [
        ring(21.0, 12.0, 0.25), [3.0, 6.5, 19.2], [2.0, -12.0, 18.4],
        [4.5, -33.0, 19.0], [14.0, -39.0, 19.6], [23.5, -39.0, 16.5],
        [23.0, -35.0, 5.0], [20.0, -19.0, 1.4], [17.6, -4.0, 0.7],
        [15.6, 3.3, 0.5]
    ];
    let u = lerp(k, ease(k), 0.3);
    let pos = spline(way, u);
    // Bank into the turns: how far the heading swings over the next stretch
    let p0 = spline(way, u - 0.02);
    let p1 = spline(way, u + 0.02);
    let p2 = spline(way, u + 0.06);
    let h0 = atan(p1[0] - p0[0], p1[2] - p0[2]);
    let h1 = atan(p2[0] - p1[0], p2[2] - p1[2]);
    let turn = h1 - h0;
    if turn > pi() { turn -= 2.0 * pi(); }
    if turn < -pi() { turn += 2.0 * pi(); }
    // Only while flying level: a heading means nothing going straight down
    let level = hump(k, 0.3, 0.72, 0.1);
    let bank = turn * 0.7 * level;
    if bank > 0.42 { bank = 0.42; }
    if bank < -0.42 { bank = -0.42; }
    // Eyes down the road ahead; at the top, on the roof again
    let ahead = spline(way, u + 0.1);
    let home = ramp(k, 0.84, 0.16);
    let at = lerp3(ahead, [2.0, 1.6, 0.6], home);
    // The wind of it
    let rush = 0.02 + 0.05 * hump(k, 0.08, 0.95, 0.2);
    shoot(t, pos, at, lerp(58.0, 66.0, hump(k, 0.1, 0.9, 0.25)), bank, rush, 7.0)
}

// Shot 5, the edit: the screen, close, and nothing moving but a cursor.
fn shot_edit(t) {
    let s = t - t_edit();
    let k = s / (t_dawn() - t_edit());
    let c = screen_at();
    let pos = [c[0] + lerp(1.02, 0.86, ease(k)), c[1] + 0.04, c[2] + lerp(0.10, 0.04, k)];
    // The key that writes it is felt
    let w = t - t_save();
    let knock = if w > 0.0 { 0.02 * exp(-6.0 * w) } else { 0.0 };
    shoot(t, pos, [c[0], c[1] + 0.01, c[2]], 32.0, 0.0, 0.0015 + knock, 1.1 + 14.0 * knock)
}

// Shot 6, dawn: low among the beds, on the line that puts the sun, when it
// is up, in the middle of the neon ring.
fn shot_dawn(t) {
    let k = (t - t_dawn()) / (t_morning() - t_dawn());
    let d = lerp(14.4, 12.6, ease(k));
    let c = ring_at();
    // Back along the morning sun's own ray
    let pos = [c[0] - 0.9478 * d, c[1] - 0.1185 * d, c[2] - 0.2962 * d];
    shoot(t, pos, c, lerp(40.0, 36.0, k), 0.0, 0.006, 1.2)
}

// Shot 7, morning: an arc round the terminal, with the plum's shadow on it.
fn shot_morning(t) {
    let k = (t - t_morning()) / (t_end() - t_morning());
    let c = screen_at();
    let a = lerp(0.95, 0.35, ease(k));
    let r = lerp(2.9, 2.1, ease(k));
    // `a` from the screen's own normal (+X), toward +Z
    let pos = [c[0] + r * cos(a), lerp(1.55, 1.3, k), c[2] + r * sin(a)];
    shoot(t, pos, [c[0] - 0.1, c[1] + 0.02, c[2]], lerp(40.0, 34.0, k), 0.0, 0.005, 1.2)
}

// ---------------------------------------------------------------------
//  The light
// ---------------------------------------------------------------------

// How much of the morning has come: 0 until the edit is written, then up
// over the dawn shot
fn day_at(t) { ramp(t, t_dawn() + 0.2, 5.6) }

fn light_world(t, sun, skyglow, sky, rain, door, fa, fb) {
    let d = day_at(t);
    // The line the film retypes: the sun's direction, its middle number
    let up = lerp(sun_night(), sun_day(), d);
    set_field(sun, "light", "direction", [0.96, up, 0.30]);
    // Nothing reaches the roof until it clears the roofline
    let lit = clamp01((up + 0.01) / 0.1);
    set_field(sun, "light", "intensity", 3.6 * lit * lit);
    set_field(sun, "light", "color", lerp3([1.0, 0.42, 0.22], [1.0, 0.72, 0.48], lit));

    set_field(sky, "sky", "zenith_color", lerp4([0.006, 0.008, 0.022, 1.0], [0.09, 0.19, 0.50, 1.0], d));
    set_field(sky, "sky", "horizon_color", lerp4([0.05, 0.035, 0.075, 1.0], [0.98, 0.50, 0.26, 1.0], d));
    set_field(sky, "sky", "haze_color", lerp4([0.13, 0.07, 0.10, 0.6], [1.0, 0.58, 0.34, 0.6], d));
    set_field(sky, "sky", "cloud_tint", lerp4([0.07, 0.06, 0.105, 0.9], [1.0, 0.72, 0.68, 0.85], d));
    set_field(sky, "sky", "cloud_coverage", lerp(0.72, 0.34, d));
    set_field(sky, "sky", "sun_glow", 0.8 * d);
    set_field(sky, "sky", "star_opacity", 0.15 * (1.0 - d));
    set_field(sky, "sky", "ambient_sky", lerp4([0.06, 0.08, 0.15, 1.0], [0.34, 0.38, 0.52, 1.0], d));
    set_field(sky, "sky", "ambient_ground", lerp4([0.10, 0.07, 0.07, 1.0], [0.20, 0.13, 0.10, 1.0], d));

    set_field(skyglow, "light", "intensity", lerp(0.55, 0.4, d));

    let fog = lerp3([0.04, 0.045, 0.085], [0.56, 0.36, 0.30], d);
    set_fog_color(fog[0], fog[1], fog[2]);
    set_fog_density(lerp(0.006, 0.0014, d));

    // The eye, used to the dark, stops down
    if d > 0.0 { set_exposure(lerp(1.0, 0.82, d)); }

    // The rain thins and stops; the lamps are only lamps by day
    set_field(rain, "particle_effect", "emission_scale", clamp01(1.0 - 1.5 * d));
    let lamps = 1.0 - 0.8 * d;
    set_field(door, "light", "intensity", 2.6 * lamps);
    set_field(fa, "light", "intensity", 2.2 * lamps);
    set_field(fb, "light", "intensity", 2.2 * lamps);
}

// The terminal's screen: how brightly it burns. Dead, two tries at coming
// on, steady, surging as the roof goes over, low while it is being typed
// on, and only a screen by day.
fn screen_level(t) {
    let b = t - t_boot();
    if b < 0.0 { return 0.0; }
    if b < 0.9 {
        // The tube warming: flickers that don't hold
        return if hash((b * 24.0).floor()) > 0.55 { 0.9 } else { 0.05 };
    }
    let steady = 1.0 + 0.06 * sin(t * 11.0);
    let surge = 1.4 * hump(t, t_wake() + 0.3, t_page() + 1.5, 1.5);
    let typing = ramp(t, t_edit() - 0.4, 0.4) * (1.0 - ramp(t, t_dawn(), 0.3));
    let day = day_at(t);
    (steady + surge) * (1.0 - 0.96 * typing) * (1.0 - 0.5 * day)
}

// The neon sun: dead tubes that stutter in the rain, and come on for good
// when the real one is behind them.
fn neon_level(t, delay) {
    let on = t - (t_dawn() + 4.4 + delay);
    if on > 0.0 {
        // Strikes, drops out once, holds
        if on > 0.12 && on < 0.2 { return 0.1; }
        return 1.0 + 0.04 * sin(t * 37.0);
    }
    // Two failed strikes while someone walks past, one as the roof goes over
    let a = t - 8.4 - delay * 0.3;
    if a > 0.0 && a < 0.5 && hash((a * 30.0).floor() + delay) > 0.6 { return 0.5; }
    let b = t - 16.8 - delay * 0.3;
    if b > 0.0 && b < 0.3 && hash((b * 30.0).floor() + delay + 3.0) > 0.5 { return 0.7; }
    0.0
}

// Where car `n` is at `t`: [x, z]. Four lanes: east and west along the
// street south of the roof, north and south along the one east of it.
fn drive(n, t) {
    let lane = n % 4;
    let speed = 9.0 + 4.0 * hash(n.to_float() * 3.7);
    let s = (t * speed + 61.0 * n.to_float()) % 300.0 - 150.0;
    if lane == 0 { [s, 22.5] }
    else if lane == 1 { [-s, 15.5] }
    else if lane == 2 { [25.5, -s] }
    else { [18.5, s] }
}

// ---------------------------------------------------------------------
//  The text
// ---------------------------------------------------------------------

// The ink everything is written in: plain white at first, phosphor green
// from the fall on, white again for the edit.
fn ink_at(t) {
    let green = ramp(t, t_fall() + 0.4, 2.2) * (1.0 - ramp(t, t_edit() - 0.6, 0.6));
    lerp3([0.86, 0.9, 0.86], [0.2, 1.0, 0.36], green)
}

// ---------------------------------------------------------------------
//  State, and the frame
// ---------------------------------------------------------------------

let sun = -1;
let skyglow = -1;
let sky = -1;
let rain = -1;
let petals = -1;
let door = -1;
let fa = -1;
let fb = -1;
let terminal = -1;
let screen_glow = -1;
let sign = -1;
let sign_glow = -1;
let antenna = -1;
let roof = -1;
let city = -1;
let cars = [];
let turned = [];        // [entity, seconds after the wake it goes over]
let last_shot = -1;
let woken = 0;          // how many of `turned` have started
let paged = false;
let cleared = false;
let saved = false;
let wiped = false;

fn on_init() {
    sun = get_entity("sun");
    skyglow = get_entity("skyglow");
    sky = get_entity("sky");
    rain = get_entity("rain");
    petals = get_entity("petals");
    door = get_entity("door_glow");
    fa = get_entity("festoon_a_glow");
    fb = get_entity("festoon_b_glow");
    terminal = get_entity("terminal");
    screen_glow = get_entity("screen_glow");
    sign = get_entity("sign");
    sign_glow = get_entity("sign_glow");
    antenna = get_entity("antenna");
    roof = get_entity("roof");
    city = get_entity("city");

    for n in 0..16 {
        let name = if n < 10 { "car_0" + n } else { "car_" + n };
        cars.push(get_entity(name));
    }

    // What goes over to text during the wake, nearest the screen first
    let order = [
        ["terminal", 0.5], ["bench", 1.0], ["chair", 1.5], ["clutter", 1.7],
        ["pot_c", 1.9], ["shrub_c", 2.0], ["festoon_a", 2.4], ["pot_a", 2.7],
        ["shrub_a", 2.8], ["bed_g", 3.0], ["bulkhead", 3.3], ["pot_b", 3.4],
        ["shrub_b", 3.5], ["pot_d", 3.7], ["shrub_d", 3.8], ["drum", 4.0],
        ["plum", 4.2], ["water_tower", 4.5], ["bed_a", 4.6], ["bed_b", 4.7],
        ["pot_f", 4.8], ["shrub_f", 4.9], ["festoon_b", 5.0], ["bed_c", 5.1],
        ["pot_e", 5.2], ["shrub_e", 5.3], ["skylight", 5.4], ["antenna", 5.5],
        ["bed_d", 5.6], ["bed_e", 5.7], ["bed_f", 5.8], ["sign", 5.9]
    ];
    for o in order {
        let id = get_entity(o[0]);
        if id >= 0 {
            set_entity_style(id, "ascii");
            set_style_param(id, "blend", 0.0);
            set_style_param(id, "transition", "dissolve");
            set_style_param(id, "color", "tint");
            set_style_param(id, "tint", [0.86, 0.9, 0.86]);
            // A thing on its own draws its whole range of glyphs, however dark it stands
            set_style_param(id, "normalize", 0.7);
            set_style_param(id, "brightness", 0.12);
            turned.push([id, o[1]]);
        }
    }
    set_post_style_param("ascii", "color", "tint");
    set_post_style_param("matrix", "blend_source", "tear");
    set_post_style_param("tron", "spacing", 4.0);
    set_post_style_param("tron", "reach", 140.0);
    set_post_style_param("tron", "dim", 0.02);
    set_post_style_param("tron", "grid", 0.1);
    set_post_style_param("tron", "edges", 0.4);
    set_post_style_param("tron", "sky_dim", 0.0);

    // The city's windows as modelled are brighter than the night wants
    for id in get_children(city) {
        set_material_emissive(id, "window_lit", 1.0, 0.66, 0.34, 1.0);
        set_material_emissive(id, "window_cool", 0.5, 0.76, 1.0, 0.8);
    }
}

fn on_update() {
    let t = total_time();
    let shot = shot_at(t);

    // --- One-shot changes ---
    if shot != last_shot {
        last_shot = shot;
        // A cut: styles that remember frames start over
        reset_style_history();
    }
    // The wake: each thing in its turn dissolves into text
    while woken < turned.len() && t >= t_wake() + turned[woken][1] {
        tween_style_param(turned[woken][0], "blend", 1.0, 1.3);
        woken += 1;
    }
    // The page: the whole frame, opened like an iris from where the screen is
    if !paged && t >= t_page() {
        paged = true;
        set_post_style_param("ascii", "reveal_shape", "iris");
        set_post_style_param("ascii", "reveal_ragged", 0.5);
        set_post_style_param("ascii", "reveal_edge", 3.0);
        set_post_style_param("ascii", "reveal", 0.16);
        tween_post_style_param("ascii", "reveal", 1.0, 3.2, "ease_in_out");
        set_wooze(#{ amplitude: 1.0 }, 2.0);
    }
    // Once the frame is all text, the props' own styles have nothing to add
    if !cleared && t >= t_page() + 3.4 {
        cleared = true;
        for o in turned { clear_entity_style(o[0]); }
    }
    // The save: morning starts
    if !saved && t >= t_save() {
        saved = true;
        set_wooze(#{ amplitude: 0.45 }, 8.0);
    }
    // Daybreak: the picture comes back from the sky down, as the light does
    if !wiped && t >= t_dawn() + 1.4 {
        wiped = true;
        set_post_style_param("ascii", "reveal_shape", "wipe");
        set_post_style_param("ascii", "reveal_angle", 270.0);
        set_post_style_param("ascii", "reveal_ragged", 0.35);
        tween_post_style_param("ascii", "reveal", 0.0, 4.2, "ease_in_out");
        start_emitter(petals);
    }

    // The film opens on black, and under it every style the film will cut
    // to is drawn once, so its pipelines are built before they are needed
    // and no cut lands on a hitch (#1159).
    let warm = t < 0.2;
    set_post_style_param("ascii", "scope", if warm || paged { "screen" } else { "entities" });
    if warm { set_post_style_param("ascii", "reveal", 0.5); }
    else if !paged { set_post_style_param("ascii", "reveal", 1.0); }

    // --- The text's ink ---
    let ink = ink_at(t);
    set_post_style_param("ascii", "tint", ink);

    // --- The fall: code rains through tears in the page; at the bottom,
    //     the wire the code hangs on ---
    let code = hump(t, t_fall() + 0.8, t_edit() - 0.3, 2.2) * 0.3;
    set_tear_shape(3.0, false);
    set_tear(if warm { 0.5 } else { code });
    set_post_style("matrix", code > 0.0 || warm);
    // (only on the climb: along the street tron floods the road with glow, #1181)
    let wire = hump(t, t_fall() + 5.8, t_edit() - 0.9, 1.1);
    set_post_style("tron", wire > 0.0 || warm);
    set_post_style_param("tron", "blend", if warm { 1.0 } else { wire * 0.7 });

    // --- The world ---
    light_world(t, sun, skyglow, sky, rain, door, fa, fb);

    let glass = screen_level(t);
    set_material_emissive(terminal, "screen", 0.25, 1.0, 0.4, 1.1 * glass);
    set_field(screen_glow, "light", "intensity", 0.9 * glass);

    let disc = neon_level(t, 0.0);
    let rays = neon_level(t, 0.35);
    set_material_emissive(sign, "neon_disc", 1.0, 0.36, 0.12, 4.0 * disc);
    set_material_emissive(sign, "neon_rays", 1.0, 0.66, 0.22, 3.4 * rays);
    set_field(sign_glow, "light", "intensity", 3.0 * (disc + rays) * 0.5);

    for n in 0..cars.len() {
        let at = drive(n, t);
        set_position(cars[n], at[0], -46.6, at[1]);
    }

    // The mast's lamp: a second on, a second off
    let blink = if (t % 2.0) < 1.0 { 1.0 } else { 0.0 };
    set_material_emissive(antenna, "beacon", 1.0, 0.08, 0.05, 5.0 * blink);

    // --- The camera ---
    let eye = if shot == 0 { shot_night(t) }
        else if shot == 1 { shot_garden(t) }
        else if shot == 2 { shot_wake(t) }
        else if shot == 3 { shot_page(t) }
        else if shot == 4 { shot_fall(t) }
        else if shot == 5 { shot_edit(t) }
        else if shot == 6 { shot_dawn(t) }
        else { shot_morning(t) };

    // The rain goes where the film looks
    set_position(rain, eye[0], eye[1] + 7.5, eye[2]);

    // --- On the lens ---
    // The page opening: a knock, and colour splitting
    let p = t - t_page();
    if p >= 0.0 && p < 1.5 {
        set_chromatic_aberration(0.8 * exp(-3.0 * p));
        set_exposure(1.0 + 0.8 * exp(-6.0 * p));
    }
    // The fall: the frame smears with the speed of it
    let k = (t - t_fall()) / (t_edit() - t_fall());
    if k > 0.0 && k < 1.0 {
        set_radial_blur(0.35 * hump(k, 0.12, 0.96, 0.18));
        set_chromatic_aberration(0.25 * hump(k, 0.1, 0.96, 0.2));
    }
    // The save: one bright frame, and the morning's first
    let w = t - t_save();
    if w >= 0.0 && w < 0.5 {
        set_exposure(1.0 + 1.6 * exp(-9.0 * w));
    }
}

// ---------------------------------------------------------------------
//  The frame's edges: bars, captions, the lines, the cards
// ---------------------------------------------------------------------

fn caption(shot, t) {
    if shot == 0 || shot == 1 { "night  ·  as rendered" }
    else if shot == 2 { "the wake  ·  one thing at a time" }
    else if shot == 3 { "the page  ·  plain text" }
    else if shot == 4 {
        if t < t_fall() + 6.0 { "the fall  ·  code" } else { "under it  ·  wire" }
    }
    else if shot == 5 { "the edit  ·  one line" }
    else if shot == 6 { "daybreak" }
    else { "morning  ·  as rendered" }
}

// `text` as far as it has been typed: `rate` characters a second from `start`
fn typed(text, t, start, rate) {
    let n = ((t - start) * rate).floor().to_int();
    if n <= 0 { return ""; }
    if n >= text.len() { return text; }
    text.sub_string(0, n)
}

// The line the film changes, as it stands `s` seconds into the edit:
// [the text before the cursor, the text after it]
fn edit_line(s) {
    let head = "direction = [0.96, ";
    let tail = ", 0.30]";
    let was = "-0.24";
    let now = "0.12";
    let note_was = "   # below the roofline";
    let note_now = "   # morning";
    // Typed out with the rest of the file, then the cursor goes to the number
    if s < 2.0 { return [typed(head + was + tail + note_was, s, 1.0, 70.0), ""]; }
    if s < 2.5 { return [head + was, tail + note_was]; }
    // Five backspaces
    if s < 3.3 {
        let gone = ((s - 2.5) / 0.16).floor().to_int() + 1;
        if gone > was.len() { gone = was.len(); }
        return [head + was.sub_string(0, was.len() - gone), tail + note_was];
    }
    if s < 3.6 { return [head, tail + note_was]; }
    // Four keys
    if s < 4.4 {
        return [head + typed(now, s, 3.45, 5.0), tail + note_was];
    }
    // And the note beside it is no longer true
    if s < 4.75 { return [head + now + tail, ""]; }
    [head + now + tail + typed(note_now, s, 4.75, 40.0), ""]
}

// Text on a fixed pitch: the HUD has no monospace face to name (#1179), so each
// character is set in the middle of a cell `cell` points wide.
fn mono(x, y, text, size, cell, color, layer) {
    for i in 0..text.len() {
        let ch = text.sub_string(i, 1);
        if ch != " " {
            draw_text(x + (i.to_float() + 0.5) * cell, y, ch, size, #{ color: color, align: "center", layer: layer });
        }
    }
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

    // What the picture is, in the lower bar
    let fade = 1.0 - ramp(t, t_end() - 2.4, 0.8);
    let size = 13.0;
    let y = if bar > size + 8.0 { h - bar * 0.5 - size * 0.6 } else { h - 30.0 };
    draw_text(28.0, y, caption(shot, t), size, #{ color: [0.74, 0.86, 0.76, 0.7 * fade], layer: 6, spacing: 1.5 });

    // Out of black
    let dark = 1.0 - ramp(t, 0.25, 1.3);
    if dark > 0.0 {
        draw_rect(0.0, 0.0, w, h, #{ color: [0.0, 0.0, 0.0, dark], layer: 4 });
    }

    // The title, over the wall going by
    let title = ramp(t, 1.0, 1.2) * (1.0 - ramp(t, 4.8, 1.0));
    if title > 0.0 {
        draw_text(w * 0.5, h * 0.5 - 34.0, "P L A I N T E X T", 44.0,
            #{ color: [0.9, 0.96, 0.92, title], align: "center", layer: 6, shadow: [0.0, 2.0, 0.0, 0.0, 0.0, 0.6 * title] });
        draw_text(w * 0.5, h * 0.5 + 28.0, "a night, and the file it is kept in", 16.0,
            #{ color: [0.9, 0.96, 0.92, title * 0.8], align: "center", layer: 6 });
    }

    // The glass, before anyone types on it: a prompt, and a cursor
    if t > t_boot() + 0.9 && t < t_page() {
        let c = screen_at();
        let blink = if (t * 2.6) % 1.0 < 0.55 { "> _" } else { ">" };
        draw_world_text(c[0] + 0.06, c[1] + 0.06, c[2] + 0.12, blink, 15.0,
            #{ color: [0.02, 0.2, 0.08, 0.95], align: "left" });
    }

    // The page and the fall: every thing says which lines of the file it is
    let named = hump(t, t_page() + 1.6, t_edit() - 0.2, 0.8);
    if named > 0.0 {
        let ink = ink_at(t);
        let labels = [
            [2.4, 5.6, 0.9, "[entities.plum.living_prop]", "lineage_seed = 61"],
            [-8.05, 2.7, 0.6, "[entities.terminal.model]", "asset = \"terminal\""],
            [-1.4, 8.3, -5.9, "[entities.water_tower.model]", "asset = \"water_tower\""],
            [10.3, 5.0, 0.4, "[entities.sign.model]", "asset = \"neon_sun\""],
            [0.0, 0.4, 8.9, "[entities.deck.model]", "asset = \"roof_deck\""],
            [0.0, -20.0, 9.2, "[entities.home.model]", "asset = \"home_tower\""],
            [12.2, -24.0, 0.0, "[entities.home.transform]", "position = [0, 0, 0]"],
            [10.0, -45.5, 19.0, "[entities.street.bounds]", "min = [-420, -47.6, -420]"],
            [22.0, -45.5, 8.0, "[entities.street.material]", "texture = \"plaintext_street\""]
        ];
        for l in labels {
            draw_world_text(l[0], l[1], l[2], l[3] + "  " + l[4], 12.0,
                #{ color: [ink[0], ink[1], ink[2], named], align: "center" });
        }
    }

    // The edit: the file, on the glass
    if shot == 5 {
        let s = t - t_edit();
        let c = screen_at();
        // The glass is 0.36 x 0.27 m, facing +X: its corners on the frame
        let a = world_to_screen(c[0], c[1] + 0.135, c[2] + 0.18);
        let b = world_to_screen(c[0], c[1] - 0.135, c[2] - 0.18);
        if a.visible && b.visible {
            let x0 = a.x.min(b.x);
            let y0 = a.y.min(b.y);
            let gw = (a.x - b.x).abs();
            let gh = (a.y - b.y).abs();
            draw_rect(x0 - gw * 0.02, y0 - gh * 0.03, gw * 1.04, gh * 1.06, #{ color: [0.0, 0.03, 0.01, 0.9 * ramp(s, 0.0, 0.3)], layer: 3 });
            let px = gw / 46.0;                    // the longest line is 42 characters
            let fs = px * 1.5;
            let lh = fs * 1.55;
            let tx = x0 + gw * 0.045;
            let ty = y0 + gh * 0.14;
            let on = ramp(s, 0.1, 0.4);
            let green = [0.45, 1.0, 0.6, 1.0 * on];
            let dim = [0.35, 1.0, 0.5, 0.62 * on];
            mono(tx, ty, typed("# plaintext.scene.toml", s, 0.3, 70.0), fs, px, dim, 4);
            mono(tx, ty + lh * 1.5, typed("[entities.sun.light]", s, 0.6, 70.0), fs, px, green, 4);
            mono(tx, ty + lh * 2.5, typed("type = \"directional\"", s, 0.85, 70.0), fs, px, green, 4);
            let line = edit_line(s);
            let before = line[0];
            mono(tx, ty + lh * 3.5, before + line[1], fs, px, green, 4);
            // The cursor: a block after what is typed, blinking unless a key is going down
            let busy = (s > 2.5 && s < 3.3) || (s > 3.45 && s < 4.4) || (s > 4.75 && s < 5.1);
            if s > 1.0 && (busy || (t * 2.6) % 1.0 < 0.55) {
                draw_rect(tx + before.len().to_float() * px, ty + lh * 3.5, px * 0.9, fs * 1.25, #{ color: [0.45, 1.0, 0.55, 0.85 * on], layer: 4 });
            }
            // Written
            if t >= t_save() {
                mono(tx, ty + lh * 5.5, "\"plaintext.scene.toml\" written", fs, px, dim, 4);
            }
        }
    }

    // The end: the screen takes the frame, and says what it was
    let page = ramp(t, t_end() - 2.2, 1.2);
    if page > 0.0 {
        draw_rect(0.0, 0.0, w, h, #{ color: [0.012, 0.02, 0.016, page], layer: 7 });
        let s = t - (t_end() - 1.5);
        let name = typed("plaintext", s, 0.0, 22.0);
        let cell = 30.0;
        let x = w * 0.5 - cell * 4.5;
        mono(x, h * 0.5 - 40.0, name, 42.0, cell, [0.4, 1.0, 0.55, 1.0], 8);
        if s > 0.0 && (t * 2.6) % 1.0 < 0.55 {
            draw_rect(x + name.len().to_float() * cell + 3.0, h * 0.5 - 36.0, 22.0, 46.0, #{ color: [0.45, 1.0, 0.55, 0.9], layer: 8 });
        }
        draw_text(w * 0.5, h * 0.5 + 26.0, "every frame drawn live by Flint, from a text file", 15.0,
            #{ color: [0.4, 1.0, 0.55, 0.75 * ramp(s, 0.6, 0.6)], align: "center", layer: 8 });
    }
}
