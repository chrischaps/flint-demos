// Murmuration's director: the tour, and everything in the garden that moves.
//
// The stations are data (demos/murmuration/tour.toml, read once with
// load_data): their words, their cameras, the exhibit entities each one
// owns. This script flies between them, plays them in order on its own
// clock when left alone (autoplay, so a stepped capture draws the same
// frames every run), and does the four things the effects can't do alone:
//
//   - flies the murmuration's emitter along a figure of eight over the
//     pool, so the forces it carries drag the flock after it
//   - flies the comet round its plinth (the trail is emitted by the metre)
//   - launches the lanterns with play_effect, lifts them with
//     set_effect_param, lets them go with stop_effect, and keeps each
//     handle until effect_alive says its last ember is out
//   - retunes the bench's inline emitter with set_field
//
// and counts what is alive (particle_count, effect_count) for the words.
//
// Rhai functions see no script-level variables, so every helper below is
// pure: what it needs comes in as arguments.

// ---------------------------------------------------------------------
//  Small maths
// ---------------------------------------------------------------------

fn pi() { 3.14159265 }
fn clamp01(x) { if x < 0.0 { 0.0 } else if x > 1.0 { 1.0 } else { x } }
fn ease(x) { let k = clamp01(x); k * k * (3.0 - 2.0 * k) }
fn lerp(a, b, k) { a + (b - a) * k }
fn lerp3(a, b, k) { [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)] }
fn len3(v) { sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) }
fn sub3(a, b) { [a[0] - b[0], a[1] - b[1], a[2] - b[2]] }
fn num(v) { if type_of(v) == "i64" { v.to_float() } else { v } }
fn vec3(a) { [num(a[0]), num(a[1]), num(a[2])] }
fn fmt1(x) { let r = (x * 10.0).round() / 10.0; `${r}` }
// 7812 as "7,812"
fn thousands(n) {
    let s = `${n}`;
    let out = "";
    let k = s.len();
    for i in 0..k {
        if i > 0 && (k - i) % 3 == 0 { out += ","; }
        out += s.sub_string(i, 1);
    }
    out
}
// A number in 0..1 from an integer: the lanterns' places, the same every run
fn hash01(n) { let x = sin(n.to_float() * 12.9898 + 4.1414) * 43758.5453; x - x.floor() }

// ---------------------------------------------------------------------
//  The ring: where slot k's exhibit is (tools/build_scene.py's place())
// ---------------------------------------------------------------------

// An exhibit-frame point (x along the ring, y up, z toward the pool) to world
fn place(tour, k, lx, ly, lz) {
    let th = num(k) * 2.0 * pi() / num(tour.tour.slots);
    let r = num(tour.tour.ring);
    let ox = sin(th);
    let oz = cos(th);
    [r * ox - lx * cos(th) - lz * ox, ly, r * oz + lx * sin(th) - lz * oz]
}

// ---------------------------------------------------------------------
//  A station's camera at u seconds into it: #{ p, a } (position, aim)
// ---------------------------------------------------------------------

fn station_pose(tour, st, u) {
    if st.camera == "orbit" {
        let c = vec3(st.center);
        let ang = (num(st.start_deg) + num(st.deg_per_s) * u) * pi() / 180.0;
        let r = num(st.radius);
        return #{ p: [c[0] + r * sin(ang), c[1] + num(st.height), c[2] + r * cos(ang)], a: c };
    }
    // exhibit: stand `dist` in from the plinth, swaying round it
    let top = num(tour.tour.top);
    let sw = num(st.sway) * sin(2.0 * pi() * u / num(st.sway_s)) * pi() / 180.0;
    let d = num(st.dist);
    let p = place(tour, st.slot, -d * sin(sw), num(st.eye), d * cos(sw));
    let a = place(tour, st.slot, 0.0, top + num(st.look), if st.contains("look_in") { num(st.look_in) } else { 0.0 });
    #{ p: p, a: a }
}

// Fly from one pose to another: eased, lifted in the middle by how far it goes
fn fly(from, to, k) {
    let e = ease(k);
    let p = lerp3(from.p, to.p, e);
    p[1] += len3(sub3(to.p, from.p)) * 0.12 * sin(pi() * e);
    #{ p: p, a: lerp3(from.a, to.a, e) }
}

// ---------------------------------------------------------------------
//  What moves on its own
// ---------------------------------------------------------------------

// The murmuration's emitter: a slow figure of eight over the pool
fn flock_at(t) {
    [8.0 * sin(t * 0.42), 11.0 + 2.0 * sin(t * 0.23 + 1.0), 5.5 * sin(t * 0.84)]
}

// The comet: round its plinth on a tilted ring, quicker on the low side
fn comet_at(tour, t) {
    let c = place(tour, 8, 0.0, num(tour.tour.top) + 1.3, 0.0);
    let th = 8.0 * 2.0 * pi() / num(tour.tour.slots);
    let a = t * 1.25 + 0.35 * sin(t * 1.25);
    let x = 1.55 * cos(a);
    let z = 0.75 * sin(a);
    // x along the ring, z toward the pool, as place() has it
    [c[0] - x * cos(th) - z * sin(th), c[1] + 0.55 * sin(a + 0.6), c[2] + x * sin(th) - z * cos(th)]
}

// Where the n-th lantern leaves the water: the pool's near half, by slot 9
fn lantern_spot(tour, n) {
    place(tour, 9, (hash01(n) - 0.5) * 10.0, 0.05, 8.0 + hash01(n + 71) * 6.0)
}

// How high a lantern is, `age` seconds after it left the water
fn lantern_y(age) { 0.05 + 0.25 * age + 0.035 * age * age }

// The bench: a value from its list, as set_field wants it
fn bench_value(tour, b, i) {
    let v = b.values[i];
    if b.key == "gravity" { return [0.0, num(v), 0.0]; }
    if b.key == "color_start" { return tour.colours[v]; }
    if type_of(v) == "string" { v } else { num(v) }
}

fn bench_text(tour, b, i) {
    let v = b.values[i];
    if b.key == "gravity" { return `[0, ${num(v)}, 0]`; }
    if b.key == "color_start" { return `"${v}"`; }
    if type_of(v) == "string" { `"${v}"` } else { `${num(v)}` }
}

// ---------------------------------------------------------------------
//  State
// ---------------------------------------------------------------------

let tour = #{};
let stations = [];
let idx = 0;              // the station on screen
let st_start = 0.0;       // when it was entered (game time)
let from_pose = ();       // the camera when it was entered, flown from
let last_pose = #{ p: [0.0, 9.0, -34.0], a: [0.0, 4.0, 0.0] };
let auto_play = true;
let auto_t = 0.0;         // autoplay's own clock: it stops while you drive
let captions = true;
let solo = false;         // O: only this station's exhibit plays
let solo_was = false;
let flock = -1;
let comet = -1;
let bench = -1;
let bench_at = [];        // each bench key's place in its values
let bench_key = 0;        // the key Up and Down have picked
let bench_note = "";      // the last change, as the component now reads
let bench_step = -1;      // autoplay's step at the bench
let bench_touched = false; // a bench key pressed: the demo stops for good
let lanterns = [];        // #{ h, born, x, z, n, gone }: gone once let go
let station_alive = 0;    // particles alive in this station's exhibit
let all_alive = 0;        // and in the whole garden
let lantern_motes = 0;
let lantern_n = 0;
let next_lantern = 1.0;
let readout = "";

fn on_init() {
    tour = load_data("demos/murmuration/tour.toml");
    stations = tour.station;
    flock = get_entity("murmuration");
    comet = get_entity("comet");
    bench = get_entity("bench");
    for b in tour.bench { bench_at.push(b.at.to_int()); }
}

fn on_update() {
    let t = total_time();
    let dt = delta_time();
    let hold = num(tour.tour.hold);
    let flight = num(tour.tour.flight);
    let want = -1;            // a station to go to, this frame
    let bench_reset = false;
    let bench_set = -1;       // a bench key whose value changed this frame

    // --- Outside: captions off for stills, a station picked by a timeline ---
    let e = expression();
    if e.contains("captions") { captions = e.captions; }
    if e.contains("station") && e.station.to_int() - 1 != idx {
        auto_play = false;
        want = e.station.to_int() - 1;
    }
    let cut = e.contains("cut") && e.cut;
    if e.contains("solo") { solo = e.solo; }

    // --- Keys ---
    if is_action_just_pressed("next_station") { auto_play = false; want = idx + 1; }
    if is_action_just_pressed("prev_station") { auto_play = false; want = idx - 1; }
    for i in 0..stations.len() {
        if i < 10 && is_action_just_pressed(`station_${(i + 1) % 10}`) { auto_play = false; want = i; }
    }
    if is_action_just_pressed("pause") {
        auto_play = !auto_play;
        if auto_play { auto_t = idx.to_float() * hold + (t - st_start); }
    }
    if is_action_just_pressed("captions") { captions = !captions; }
    if is_action_just_pressed("solo") { solo = !solo; }
    if is_action_just_pressed("burst") {
        for name in stations[idx].entities { emit_burst(get_entity(name), 40); }
    }
    if is_action_just_pressed("lantern") { next_lantern = t; }

    // --- Autoplay's clock ---
    if auto_play {
        auto_t += dt;
        let a = (auto_t / hold).floor().to_int() % stations.len();
        if a != idx { want = a; }
    }

    // --- Going to a station: fly from wherever the camera is ---
    let moved = false;
    if want != -1 {
        let n = stations.len();
        idx = ((want % n) + n) % n;
        st_start = t;
        from_pose = if cut { () } else { last_pose };
        moved = true;
        if stations[idx].id == "bench" { bench_reset = true; bench_step = -1; }
    }
    let st = stations[idx];
    let u = t - st_start;

    // --- Solo: every other exhibit stops (its motes in flight finish) ---
    if solo != solo_was || (solo && moved) {
        for s in stations {
            let on = !solo || s.id == st.id;
            for name in s.entities {
                if on { start_emitter(get_entity(name)); } else { stop_emitter(get_entity(name)); }
            }
        }
        solo_was = solo;
    }

    // --- The camera (the overview keeps the flock in frame) ---
    let pose = station_pose(tour, st, u);
    if st.contains("follow") {
        pose.a = lerp3(pose.a, flock_at(t), num(st.follow));
    }
    if from_pose != () && u < flight {
        pose = fly(from_pose, pose, u / flight);
    }
    set_camera_position(pose.p[0], pose.p[1], pose.p[2]);
    set_camera_target(pose.a[0], pose.a[1], pose.a[2]);
    last_pose = pose;

    // --- The flock and the comet ---
    let f = flock_at(t);
    set_position(flock, f[0], f[1], f[2]);
    let c = comet_at(tour, t);
    set_position(comet, c[0], c[1], c[2]);

    // --- Lanterns: one off the water every 2.2 s, up to nine aloft ---
    // The garden opens with six already climbing: each placed at the height
    // its age puts it, its flame prewarmed (play_effect's fifth argument)
    if lantern_n == 0 {
        for i in 0..6 {
            lantern_n += 1;
            let age = 2.2 * (6 - i).to_float();
            let p = lantern_spot(tour, lantern_n);
            let h = play_effect("lantern", p[0], lantern_y(age), p[2], 1.5);
            lanterns.push(#{ h: h, born: t - age, x: p[0], z: p[2], n: lantern_n, gone: false });
        }
    }
    let aloft = 0;
    for l in lanterns { if !l.gone { aloft += 1; } }
    if t >= next_lantern && aloft < 9 {
        lantern_n += 1;
        let p = lantern_spot(tour, lantern_n);
        let h = play_effect("lantern", p[0], p[1], p[2]);
        play_effect("ripple", p[0], 0.03, p[2]);
        lanterns.push(#{ h: h, born: t, x: p[0], z: p[2], n: lantern_n, gone: false });
        next_lantern = t + 2.2;
    }
    // A lantern let go at 19 m stops emitting; its handle is kept until its
    // last ember is out, which effect_alive tells
    let keep = [];
    let top = 0.0;
    lantern_motes = 0;
    for l in lanterns {
        if !effect_alive(l.h) { continue; }
        lantern_motes += effect_count(l.h);
        if l.gone { keep.push(l); continue; }
        let age = t - l.born;
        // Rising, faster once clear of the water, drifting with a slow wind
        let y = lantern_y(age);
        set_effect_param(l.h, "y", y);
        set_effect_param(l.h, "x", l.x + 0.12 * age + 0.3 * sin(age * 0.7 + l.n.to_float()));
        set_effect_param(l.h, "z", l.z - 0.06 * age);
        set_effect_param(l.h, "emission_scale", 1.0 - 0.6 * clamp01((y - 8.0) / 10.0));
        if y > 19.0 { stop_effect(l.h); l.gone = true; } else if y > top { top = y; }
        keep.push(l);
    }
    lanterns = keep;
    aloft = 0;
    for l in lanterns { if !l.gone { aloft += 1; } }

    // --- The bench ---
    let benches = tour.bench;
    let nb = benches.len();
    if is_action_just_pressed("bench_up") { bench_key = (bench_key + nb - 1) % nb; }
    if is_action_just_pressed("bench_down") { bench_key = (bench_key + 1) % nb; }
    if is_action_just_pressed("bench_more") && bench_at[bench_key] < benches[bench_key].values.len() - 1 {
        bench_at[bench_key] += 1;
        bench_set = bench_key;
    }
    if is_action_just_pressed("bench_less") && bench_at[bench_key] > 0 {
        bench_at[bench_key] -= 1;
        bench_set = bench_key;
    }
    if is_action_just_pressed("bench_reset") { bench_reset = true; }
    for k in ["bench_up", "bench_down", "bench_more", "bench_less", "bench_reset"] {
        if is_action_just_pressed(k) { bench_touched = true; }
    }
    if bench_reset {
        for i in 0..nb {
            bench_at[i] = benches[i].at.to_int();
            set_field(bench, "particle_emitter", benches[i].key, bench_value(tour, benches[i], bench_at[i]));
        }
        bench_note = "every key as the scene wrote it";
    }
    // Until you touch it, the bench walks its own list of changes
    if !bench_touched && st.id == "bench" && u > flight {
        let demo = tour.bench_demo;
        let k = ((u - flight) / num(demo.every)).floor().to_int();
        if k != bench_step && k < demo.steps.len() {
            bench_step = k;
            let step = demo.steps[k];
            for i in 0..nb {
                if benches[i].key == step[0] { bench_key = i; bench_at[i] = step[1].to_int(); bench_set = i; }
            }
        }
    }
    if bench_set >= 0 {
        let b = benches[bench_set];
        set_field(bench, "particle_emitter", b.key, bench_value(tour, b, bench_at[bench_set]));
        bench_note = `${b.key} = ${bench_text(tour, b, bench_at[bench_set])}`;
    }

    // --- What is alive: this station's exhibit, and the whole garden ---
    station_alive = 0;
    all_alive = lantern_motes;
    for s in stations {
        for name in s.entities {
            let n = particle_count(get_entity(name));
            all_alive += n;
            if s.id == st.id { station_alive += n; }
        }
    }
    if st.id == "lanterns" { station_alive = lantern_motes; }

    // --- The live readout ---
    readout = st.readout;
    if st.readout == "lanterns" {
        readout = `${aloft} lanterns aloft, ${lanterns.len() - aloft} burning out  ·  ${lantern_n} launched  ·  the highest at ${fmt1(top)} m  ·  let go at 19 m`;
    } else if st.readout == "bench" {
        readout = if bench_note == "" { "set_field(bench, \"particle_emitter\", key, value)" } else { `set_field  ·  ${bench_note}` };
    } else if st.id == "comet" {
        let back = comet_at(tour, t - 0.05);
        let v = len3(sub3(c, back)) / 0.05;
        readout = `${fmt1(v)} m/s, so ${(v * 60.0).round().to_int()} trail motes a second  ·  ` + st.readout;
    }
}

// ---------------------------------------------------------------------
//  The frame: the station's words, where the tour is, the keys
// ---------------------------------------------------------------------

fn on_draw_ui() {
    if stations.len() == 0 || !captions { return; }
    let w = screen_width();
    let h = screen_height();
    let t = total_time();
    let st = stations[idx];
    let u = t - st_start;
    let flight = num(tour.tour.flight);
    let ink = [0.95, 0.94, 0.98];
    let gold = [0.98, 0.82, 0.55];
    let shadow = [0.0, 1.0, 0.0, 0.0, 0.0, 0.5];

    draw_text(32.0, 26.0, "M U R M U R A T I O N", 15.0, #{ color: [ink[0], ink[1], ink[2], 0.85], layer: 6, spacing: 1.0, shadow: shadow });
    draw_text(32.0, 46.0, `the particles package  ·  ${thousands(all_alive)} motes alive, every one simulated live by Flint`, 11.0,
        #{ color: [ink[0], ink[1], ink[2], 0.6], layer: 6, shadow: shadow });

    // The words fade in once the flight lands
    let a = ease((u - flight * 0.6) / 1.0);
    if a > 0.0 {
        let lines = st.lines;
        let panel_h = 76.0 + 20.0 * lines.len().to_float() + 26.0;
        let y0 = h - panel_h - 34.0;
        draw_rect(0.0, y0 - 18.0, w * 0.62, panel_h + 52.0,
            #{ color: [0.01, 0.012, 0.03, 0.5 * a], rounding: [0.0, 18.0, 0.0, 0.0], layer: 4 });
        let n = if idx + 1 < 10 { `0${idx + 1}` } else { `${idx + 1}` };
        draw_text(34.0, y0, `${n}  /  ${stations.len()}     ${thousands(station_alive)} alive`, 11.0, #{ color: [gold[0], gold[1], gold[2], 0.9 * a], layer: 6, spacing: 1.5 });
        draw_text(34.0, y0 + 16.0, st.title, 30.0, #{ color: [ink[0], ink[1], ink[2], a], layer: 6 });
        let y = y0 + 60.0;
        for line in lines {
            draw_text(34.0, y, line, 14.5, #{ color: [ink[0], ink[1], ink[2], 0.86 * a], layer: 6 });
            y += 20.0;
        }
        if readout != "" {
            draw_line(34.0, y + 8.0, 70.0, y + 8.0, #{ color: [gold[0], gold[1], gold[2], 0.8 * a], thickness: 1.5, layer: 6 });
            draw_text(34.0, y + 16.0, readout, 12.0, #{ color: [0.96, 0.88, 0.74, 0.95 * a], font: "monospace", layer: 6 });
        }
    }

    // The bench's keys and values, top right
    if st.id == "bench" && a > 0.0 {
        let nb = tour.bench.len();
        let x = w - 330.0;
        let y = 120.0;
        draw_rect(x - 16.0, y - 14.0, 300.0, 22.0 * nb.to_float() + 24.0,
            #{ color: [0.01, 0.012, 0.03, 0.5 * a], rounding: [12.0, 12.0, 12.0, 12.0], layer: 4 });
        for i in 0..nb {
            let b = tour.bench[i];
            let on = i == bench_key;
            let col = if on { [gold[0], gold[1], gold[2], a] } else { [ink[0], ink[1], ink[2], 0.65 * a] };
            let yy = y + 22.0 * i.to_float();
            draw_text(x, yy, if on { `> ${b.key}` } else { `  ${b.key}` }, 12.0, #{ color: col, font: "monospace", layer: 6 });
            draw_text(x + 268.0, yy, bench_text(tour, b, bench_at[i]), 12.0, #{ color: col, font: "monospace", align: "right", layer: 6 });
        }
    }

    // Where the tour is: a tick a station, autoplay's progress in the lit one
    let n = stations.len();
    let tick = 18.0;
    let x0 = w - 34.0 - n.to_float() * (tick + 5.0);
    let hold = num(tour.tour.hold);
    for i in 0..n {
        let x = x0 + i.to_float() * (tick + 5.0);
        let on = i == idx;
        draw_rect(x, 30.0, tick, 3.0, #{ color: [ink[0], ink[1], ink[2], if on { 0.35 } else { 0.2 }], layer: 6 });
        if on {
            let k = if auto_play { clamp01(u / hold) } else { 1.0 };
            draw_rect(x, 30.0, tick * k, 3.0, #{ color: [gold[0], gold[1], gold[2], 0.95], layer: 7 });
        }
    }
    let mode = if auto_play { "autoplay  ·  P holds it" } else { "held  ·  P plays on" };
    if solo { mode += "  ·  solo"; }
    draw_text(w - 34.0, 42.0, mode, 11.0, #{ color: [ink[0], ink[1], ink[2], 0.6], align: "right", layer: 6, shadow: shadow });

    let keys = if st.id == "bench" { "Up, Down  key  ·  -, =  value  ·  R reset  ·  Left, Right  stations  ·  H words" }
        else { "Left, Right  stations  ·  B burst  ·  O solo  ·  Space lantern  ·  F3 counts  ·  H words" };
    draw_text(w - 34.0, h - 30.0, keys, 11.0, #{ color: [ink[0], ink[1], ink[2], 0.55], align: "right", layer: 6, shadow: shadow });
}
