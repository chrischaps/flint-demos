// Relief's director: the tour, the walk, and everything that moves.
//
// The stations are data (demos/relief/tour.toml, read once with load_data):
// their words, their cameras and their light. This script flies between
// them, plays them in order on its own clock when left alone (autoplay, so
// a stepped capture draws the same frames every run), and hands the camera
// to the character controller when you walk (Tab).
//
// Rhai functions see no script-level variables, so every helper below is
// pure: what it needs comes in as arguments.

// ---------------------------------------------------------------------
//  The island
// ---------------------------------------------------------------------

// The ground or the sea, whichever is higher
fn surface(x, z) {
    let g = terrain_height(x, z);
    if g < 0.0 { 0.0 } else { g }
}

// The ridge the lanterns stand along and the wisp skims: north-west point
// to the peak to the south-east point, as (x, z)
fn ridge() {
    [[-38.0, -112.0], [-26.0, -80.0], [-14.0, -46.0], [-4.0, -16.0], [7.0, 8.0],
     [26.0, 26.0], [48.0, 46.0], [74.0, 74.0], [96.0, 100.0], [114.0, 124.0]]
}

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
fn norm3(v) { let l = len3(v); if l < 0.0001 { [0.0, 1.0, 0.0] } else { [v[0] / l, v[1] / l, v[2] / l] } }
fn num(v) { if type_of(v) == "i64" { v.to_float() } else { v } }
fn vec3(a) { [num(a[0]), num(a[1]), num(a[2])] }
fn fmt1(x) { let r = (x * 10.0).round() / 10.0; `${r}` }
fn fmt2(x) { let r = (x * 100.0).round() / 100.0; `${r}` }

// Catmull-Rom through (x, z) points, u in 0..1 by segment
fn path2(pts, u) {
    let n = pts.len() - 1;
    let f = clamp01(u) * n.to_float();
    let i = f.floor().to_int();
    if i >= n { i = n - 1; }
    let t = f - i.to_float();
    let p0 = if i == 0 { pts[0] } else { pts[i - 1] };
    let p1 = pts[i];
    let p2 = pts[i + 1];
    let p3 = if i + 2 > n { pts[n] } else { pts[i + 2] };
    let t2 = t * t;
    let t3 = t2 * t;
    let out = [];
    for c in 0..2 {
        out.push(0.5 * ((2.0 * p1[c]) + (-p0[c] + p2[c]) * t
            + (2.0 * p0[c] - 5.0 * p1[c] + 4.0 * p2[c] - p3[c]) * t2
            + (-p0[c] + 3.0 * p1[c] - 3.0 * p2[c] + p3[c]) * t3));
    }
    out
}

// ---------------------------------------------------------------------
//  The wisp: down the ridge and back, a slow there-and-back
// ---------------------------------------------------------------------

fn wisp_u(u) {
    // 40 s each way; a triangle wave eased at its turns
    let cycle = (u / 40.0) % 2.0;
    let k = if cycle < 1.0 { cycle } else { 2.0 - cycle };
    0.04 + 0.92 * ease(k)
}

fn wisp_at(u) {
    let p = path2(ridge(), wisp_u(u));
    [p[0], surface(p[0], p[1]) + 2.4 + 0.35 * sin(u * 2.1), p[1]]
}

// ---------------------------------------------------------------------
//  A station's camera at u seconds into it: #{ p, a } (position, aim)
// ---------------------------------------------------------------------

fn station_pose(st, u) {
    let cam = st.camera;
    if cam == "orbit" {
        let c = vec3(st.center);
        let ang = (num(st.start_deg) + num(st.deg_per_s) * u) * pi() / 180.0;
        let r = num(st.radius);
        return #{ p: [c[0] + r * sin(ang), c[1] + num(st.height), c[2] + r * cos(ang)], a: c };
    }
    if cam == "dolly" {
        let k = ease(u / num(st.seconds));
        let p = lerp3(vec3(st.from), vec3(st.to), k);
        let a = lerp3(vec3(st.look_from), vec3(st.look_to), k);
        if st.contains("ground") {
            p[1] = surface(p[0], p[2]) + num(st.ground) + p[1];
            a[1] = surface(a[0], a[2]) + a[1];
        }
        return #{ p: p, a: a };
    }
    if cam == "wisp" {
        let w = wisp_at(u);
        let behind = wisp_at(u - 2.2);
        let back = sub3(behind, w);
        let p = [w[0] + back[0] * 2.4 + 3.0, w[1] + 5.5, w[2] + back[2] * 2.4 - 3.0];
        return #{ p: p, a: [w[0], w[1] - 0.5, w[2]] };
    }
    #{ p: [0.0, 120.0, 200.0], a: [0.0, 0.0, 0.0] }
}

// Fly from one pose to another: eased, lifted in the middle by how far it goes
fn fly(from, to, k) {
    let e = ease(k);
    let p = lerp3(from.p, to.p, e);
    let lift = len3(sub3(to.p, from.p)) * 0.18 * sin(pi() * e);
    p[1] += lift;
    #{ p: p, a: lerp3(from.a, to.a, e) }
}

// ---------------------------------------------------------------------
//  The sun: a named light from the tour, or the sweep
// ---------------------------------------------------------------------

fn sun_target(tour, name, u) {
    if name == "sweep" {
        // Noon to the last light over a station: round from the east, down
        let k = clamp01(u / 15.0);
        let az = lerp(40.0, 250.0, k) * pi() / 180.0;
        let el = lerp(55.0, 7.0, ease(k)) * pi() / 180.0;
        let warm = ease((k - 0.4) / 0.6);
        return #{
            direction: [cos(el) * sin(az), sin(el), cos(el) * cos(az)],
            color: lerp3([1.0, 0.94, 0.84], [1.0, 0.58, 0.34], warm),
            intensity: lerp(2.7, 1.8, warm),
            fog: lerp3([0.72, 0.76, 0.80], [0.66, 0.54, 0.48], warm),
        };
    }
    let s = tour.suns[name];
    #{ direction: vec3(s.direction), color: vec3(s.color), intensity: num(s.intensity), fog: vec3(s.fog) }
}

fn sun_mix(cur, to, k) {
    #{
        direction: norm3(lerp3(cur.direction, to.direction, k)),
        color: lerp3(cur.color, to.color, k),
        intensity: lerp(cur.intensity, to.intensity, k),
        fog: lerp3(cur.fog, to.fog, k),
    }
}

// ---------------------------------------------------------------------
//  State
// ---------------------------------------------------------------------

let tour = #{};
let stations = [];
let idx = 0;              // the station on screen
let st_start = 0.0;       // when it was entered (game time)
let from_pose = ();       // the camera when it was entered, flown from
let last_pose = #{ p: [-150.0, 70.0, 210.0], a: [0.0, 10.0, 0.0] };
let auto_play = true;
let auto_t = 0.0;         // autoplay's own clock: it stops while you drive
let walking = false;
let captions = true;
let sun = -1;
let island = -1;
let wind = 0.14;          // the grass's wind strength this frame (the gust)
let player = -1;
let sun_now = ();
let sun_pick = "";        // T's choice over the station's ("" = the station's)
let look_pick = -1;       // L's choice (-1 = the station's)
let station_look = -1;    // the looks station's current look
let lanterns = [];
let lantern_spots = [];
let wisp = -1;
let boulders = [];
let next_boulder = 0.0;
let boulder_n = 0;
let readout = "";
let land_m2 = 0.0;        // measured once at the start, by asking the ground
let peak = 0.0;

fn on_init() {
    tour = load_data("demos/relief/tour.toml");
    stations = tour.station;
    sun = get_entity("sun");
    island = get_entity("island");
    player = get_entity("player");

    // How much land there is and how high it goes, asked of the ground on a
    // 4 m grid, so the first station's numbers are the land's own
    let x = -254.0;
    while x < 256.0 {
        let z = -254.0;
        while z < 256.0 {
            let g = terrain_height(x, z);
            if g > 0.0 { land_m2 += 16.0; }
            if g > peak { peak = g; }
            z += 4.0;
        }
        x += 4.0;
    }
    sun_now = sun_target(tour, "day", 0.0);

    // Build the looks now, on worker threads, so the frame that shows one
    // doesn't stop for it
    for name in ["watercolor", "ink_wash", "graphite", "coloured_pencil", "blueprint", "charcoal"] {
        prepare_look(name);
    }

    // The lanterns: fourteen down the ridge, each stood where the ground is.
    // Hidden until the terrain_height station raises them.
    for i in 0..14 {
        let u = 0.03 + 0.94 * i.to_float() / 13.0;
        let p = path2(ridge(), u);
        let side = if i % 2 == 0 { 5.0 } else { -5.0 };
        let x = p[0] + side;
        let z = p[1] - side * 0.6;
        let y = terrain_height(x, z);
        let l = spawn_entity(`lantern_${i}`);
        set_field(l, "transform", "position", [x, y, z]);
        set_field(l, "transform", "scale", [0.075, 0.075, 0.075]);
        set_field(l, "model", "asset", "Lantern");
        set_field(l, "light", "type", "point");
        set_field(l, "light", "color", [1.0, 0.62, 0.28]);
        set_field(l, "light", "intensity", 0.0);
        set_field(l, "light", "radius", 14.0);
        set_visible(l, false);
        lanterns.push(l);
        lantern_spots.push([x, y, z]);
    }

    // The wisp
    wisp = spawn_entity("wisp");
    set_field(wisp, "transform", "position", wisp_at(0.0));
    set_field(wisp, "transform", "scale", [0.35, 0.35, 0.35]);
    set_field(wisp, "model", "asset", "Sphere");
    set_field(wisp, "material", "color", [1.0, 0.85, 0.6, 1.0]);
    set_field(wisp, "material", "emissive", [1.0, 0.7, 0.35]);
    set_field(wisp, "material", "emissive_strength", 6.0);
    set_field(wisp, "light", "type", "point");
    set_field(wisp, "light", "color", [1.0, 0.75, 0.45]);
    set_field(wisp, "light", "intensity", 30.0);
    set_field(wisp, "light", "radius", 12.0);
}

// A boulder, the n-th let go: where it starts and how big it is
fn make_boulder(n) {
    let b = spawn_entity(`boulder_${n}`);
    let f = n.to_float();
    let z = -83.0 + sin(f * 2.7) * 5.0;
    let x = 4.0 + sin(f * 1.3) * 2.0;
    let s = 1.1 + 0.6 * (0.5 + 0.5 * sin(f * 4.1));
    set_field(b, "transform", "position", [x, terrain_height(x, z) + s + 0.5, z]);
    set_field(b, "transform", "scale", [s, s, s]);
    set_field(b, "model", "asset", "Sphere");
    set_field(b, "material", "color", [0.46, 0.44, 0.41, 1.0]);
    set_field(b, "material", "roughness", 0.95);
    set_field(b, "collider", "shape", "sphere");
    set_field(b, "collider", "size", [1.0, 1.0, 1.0]);
    set_field(b, "collider", "friction", 0.7);
    set_field(b, "rigidbody", "body_type", "dynamic");
    set_field(b, "rigidbody", "mass", 400.0 * s * s * s);
    b
}

fn on_update() {
    let t = total_time();
    let dt = delta_time();
    let hold = num(tour.tour.hold);
    let flight = num(tour.tour.flight);

    let want = -1;            // a station to go to, this frame

    // --- Outside: captions off for stills, a station picked by a timeline ---
    let e = expression();
    if e.contains("captions") { captions = e.captions; }
    if e.contains("station") {
        // A timeline that names a station holds it, even the one autoplay
        // is already on
        auto_play = false;
        if e.station.to_int() - 1 != idx { want = e.station.to_int() - 1; }
    }
    // ...and `cut`: start that station where it starts, with no flight in
    let cut = e.contains("cut") && e.cut;

    // --- Keys ---
    if is_action_just_pressed("walk") {
        walking = !walking;
        if walking {
            // You walk from where the player stands, at the foot of the walk
            // station's path. Putting them where the camera is would take
            // set_position, which a character keeps for one frame only
            // (Flint#1733); once that's fixed:
            //   set_position(player, x, terrain_height(x, z) + 1.2, z);
            set_cursor_captured(true);
        } else {
            set_cursor_captured(false);
            let cp = get_camera_position();
            let cd = get_camera_direction();
            last_pose = #{ p: [cp.x, cp.y, cp.z], a: [cp.x + cd.x * 10.0, cp.y + cd.y * 10.0, cp.z + cd.z * 10.0] };
            want = idx;
        }
    }
    if is_action_just_pressed("next_station") { auto_play = false; want = idx + 1; }
    if is_action_just_pressed("prev_station") { auto_play = false; want = idx - 1; }
    for i in 0..stations.len() {
        if i < 9 && is_action_just_pressed(`station_${i + 1}`) { auto_play = false; want = i; }
    }
    if is_action_just_pressed("pause") {
        auto_play = !auto_play;
        if auto_play { auto_t = idx.to_float() * hold + (t - st_start); }
    }
    if is_action_just_pressed("captions") { captions = !captions; }
    if is_action_just_pressed("recipe") { load_scene("demos/relief/strata/1_perlin.scene.toml"); }
    if is_action_just_pressed("boulders") {
        for k in 0..4 {
            boulder_n += 1;
            boulders.push(make_boulder(boulder_n));
        }
    }
    if is_action_just_pressed("sun") {
        sun_pick = if sun_pick == "" { "morning" } else if sun_pick == "morning" { "day" }
            else if sun_pick == "day" { "dusk" } else { "" };
    }
    if is_action_just_pressed("look") {
        let looks = ["watercolor", "ink_wash", "graphite", "coloured_pencil", "blueprint", "charcoal"];
        look_pick += 1;
        if look_pick >= looks.len() { look_pick = -1; clear_look(0.8); }
        else { set_look(looks[look_pick], 0.8); }
    }

    // --- Autoplay's clock ---
    if auto_play && !walking {
        auto_t += dt;
        let a = (auto_t / hold).floor().to_int() % stations.len();
        if a != idx { want = a; }
    }

    // --- Going to a station: fly from wherever the camera is ---
    if want != -1 {
        let n = stations.len();
        idx = ((want % n) + n) % n;
        st_start = t;
        from_pose = if cut { () } else { last_pose };
        if station_look >= 0 && stations[idx].id != "looks" && look_pick < 0 {
            clear_look(1.2);
            station_look = -1;
        }
    }
    let st = stations[idx];
    let u = t - st_start;

    // --- The camera ---
    if !walking {
        let pose = station_pose(st, u);
        if from_pose != () && u < flight {
            pose = fly(from_pose, pose, u / flight);
        }
        // Never under the ground or the sea
        let floor = surface(pose.p[0], pose.p[2]) + 1.0;
        if pose.p[1] < floor { pose.p[1] = floor; }
        set_camera_position(pose.p[0], pose.p[1], pose.p[2]);
        set_camera_target(pose.a[0], pose.a[1], pose.a[2]);
        last_pose = pose;
    }

    // --- The sun ---
    let sname = if sun_pick != "" { sun_pick } else { st.sun };
    let target = sun_target(tour, sname, u);
    sun_now = sun_mix(sun_now, target, 1.0 - exp(-dt * 1.6));
    set_field(sun, "light", "direction", sun_now.direction);
    set_field(sun, "light", "color", sun_now.color);
    set_field(sun, "light", "intensity", sun_now.intensity);
    set_post("fog_color", sun_now.fog);

    // --- The grass: a gust crosses the grass station, rising for 2.5 s,
    // swinging the wind round towards the sea, and dying away by 13 s ---
    let gust = if st.id == "grass" { ease((u - 4.0) / 2.5) * (1.0 - ease((u - 10.0) / 3.0)) } else { 0.0 };
    wind = lerp(0.14, 0.62, gust);
    set_field(island, "terrain", "grass.wind_strength", wind);
    set_field(island, "terrain", "grass.wind_speed", lerp(1.0, 1.9, gust));
    set_field(island, "terrain", "grass.wind_direction", lerp3([0.8, 0.0, 0.5], [0.15, 0.0, 1.0], gust));

    // --- Looks: the looks station turns through its list ---
    if st.id == "looks" && look_pick < 0 && u > flight * 0.5 {
        let list = st.looks;
        let k = ((u - flight * 0.5) / 2.8).floor().to_int() % list.len();
        if k != station_look {
            station_look = k;
            set_look(list[k], 0.9);
        }
    }

    // --- The lanterns: raised one by one at the terrain_height station ---
    let lit = if st.id == "height" { clamp01((u - 1.0) / 6.0) } else if st.id == "walk" || st.id == "looks" { 1.0 } else { 0.0 };
    for i in 0..lanterns.len() {
        let k = ease(lit * 14.0 - i.to_float());
        let l = lanterns[i];
        let s = lantern_spots[i];
        set_visible(l, k > 0.001);
        set_position(l, s[0], s[1] + (1.0 - k) * 14.0, s[2]);
        set_field(l, "light", "intensity", 40.0 * k);
    }

    // --- The wisp, asking the ground every frame ---
    let w = wisp_at(if st.id == "height" { u } else { t });
    set_position(wisp, w[0], w[1], w[2]);
    set_visible(wisp, st.id == "height" || st.id == "walk");

    // --- Boulders: the underfoot station lets one go every 1.4 s for 9 s ---
    if st.id == "underfoot" && !walking && u > 1.5 && u < 10.5 && t >= next_boulder {
        boulder_n += 1;
        boulders.push(make_boulder(boulder_n));
        next_boulder = t + 1.4;
    }

    // Keep the slope to a dozen
    while boulders.len() > 12 {
        despawn_entity(boulders[0]);
        boulders.remove(0);
    }

    // --- The live readout ---
    readout = "";
    if st.id == "island" {
        let km = (land_m2 / 1000.0).round().to_int();
        readout = `513 x 513 heights  ·  8 x 8 chunks  ·  ${km},000 sq m above the sea  ·  peak ${fmt1(peak)} m`;
    } else if st.id == "recipe" {
        readout = "seed 70  ·  7 height layers  ·  5 splat rules and a fallback  ·  100 m from height 0 to 1";
    } else if st.id == "layers" {
        readout = "of the land:  grass 51%  ·  earth 29%  ·  rock 15%  ·  sand 5%";
    } else if st.id == "grass" {
        let c = last_pose.p;
        readout = `ground under the lens  ${fmt1(terrain_height(c[0], c[2]))} m  ·  lens ${fmt1(c[1] - terrain_height(c[0], c[2]))} m above it  ·  wind ${fmt2(wind)} m`;
    } else if st.id == "underfoot" {
        let rolling = 0;
        let lowest = 999.0;
        for b in boulders {
            let p = get_position(b);
            if p.y < lowest { lowest = p.y; }
            if p.y > 0.0 { rolling += 1; }
        }
        readout = if boulders.len() == 0 { "a heightfield collider: one height a vertex" } else { `${boulders.len()} boulders  ·  ${rolling} above the waterline  ·  lowest at ${fmt1(lowest)} m` };
    } else if st.id == "height" {
        let g = terrain_height(w[0], w[2]);
        readout = if g < 0.0 { `terrain_height under the wisp  =  ${fmt2(g)} m: the sea bed, so it rides the water` }
            else { `terrain_height under the wisp  =  ${fmt2(g)} m` };
    } else if st.id == "light" {
        let el = asin(sun_now.direction[1]) * 180.0 / pi();
        readout = `the sun ${fmt1(el)}° above the sea`;
    } else if st.id == "looks" {
        readout = `look:  ${get_look()}`;
    }
}

// ---------------------------------------------------------------------
//  The frame: the station's words, where you are, the keys
// ---------------------------------------------------------------------

fn on_draw_ui() {
    if stations.len() == 0 { return; }
    let w = screen_width();
    let h = screen_height();
    let t = total_time();
    let st = stations[idx];
    let u = t - st_start;
    let flight = num(tour.tour.flight);
    let ink = [0.97, 0.95, 0.90];

    if !captions { return; }

    // The mark, top left
    draw_text(32.0, 26.0, "R E L I E F", 15.0, #{ color: [ink[0], ink[1], ink[2], 0.85], layer: 6, spacing: 1.0,
        shadow: [0.0, 1.0, 0.0, 0.0, 0.0, 0.45] });
    draw_text(32.0, 46.0, "the terrain package  ·  every frame drawn live by Flint", 11.0,
        #{ color: [ink[0], ink[1], ink[2], 0.6], layer: 6, shadow: [0.0, 1.0, 0.0, 0.0, 0.0, 0.4] });

    // The words fade in once the flight lands
    let a = if walking { 0.0 } else { ease((u - flight * 0.6) / 1.0) };
    if a > 0.0 {
        let lines = st.lines;
        let panel_h = 76.0 + 20.0 * lines.len().to_float() + 26.0;
        let y0 = h - panel_h - 34.0;
        draw_rect(0.0, y0 - 18.0, w * 0.62, panel_h + 52.0,
            #{ color: [0.02, 0.03, 0.04, 0.42 * a], rounding: [0.0, 18.0, 0.0, 0.0], layer: 4 });
        let n = `0${idx + 1}`;
        draw_text(34.0, y0, `${n}  /  0${stations.len()}`, 11.0, #{ color: [0.95, 0.78, 0.52, 0.9 * a], layer: 6, spacing: 1.5 });
        draw_text(34.0, y0 + 16.0, st.title, 30.0, #{ color: [ink[0], ink[1], ink[2], a], layer: 6 });
        let y = y0 + 60.0;
        for line in lines {
            draw_text(34.0, y, line, 14.5, #{ color: [ink[0], ink[1], ink[2], 0.86 * a], layer: 6 });
            y += 20.0;
        }
        if readout != "" {
            draw_line(34.0, y + 8.0, 70.0, y + 8.0, #{ color: [0.95, 0.78, 0.52, 0.8 * a], thickness: 1.5, layer: 6 });
            draw_text(34.0, y + 16.0, readout, 12.0, #{ color: [0.95, 0.86, 0.70, 0.95 * a], font: "monospace", layer: 6 });
        }
    }

    // Where the tour is: a tick a station, autoplay's progress in the lit one
    let n = stations.len();
    let tick = 22.0;
    let x0 = w - 34.0 - n.to_float() * (tick + 6.0);
    let hold = num(tour.tour.hold);
    for i in 0..n {
        let x = x0 + i.to_float() * (tick + 6.0);
        let on = i == idx;
        draw_rect(x, 30.0, tick, 3.0, #{ color: [ink[0], ink[1], ink[2], if on { 0.35 } else { 0.22 }], layer: 6 });
        if on {
            let k = if auto_play { clamp01(u / hold) } else { 1.0 };
            draw_rect(x, 30.0, tick * k, 3.0, #{ color: [0.95, 0.78, 0.52, 0.95], layer: 7 });
        }
    }
    let mode = if walking { "walking  ·  Tab: back to the tour" } else if auto_play { "autoplay  ·  P holds it" } else { "held  ·  P plays on" };
    draw_text(w - 34.0, 42.0, mode, 11.0, #{ color: [ink[0], ink[1], ink[2], 0.6], align: "right", layer: 6, shadow: [0.0, 1.0, 0.0, 0.0, 0.0, 0.4] });

    // The keys, bottom right
    let keys = if walking { "WASD  mouse  Shift  Space  ·  Tab tour  ·  H words" }
        else { "← →  stations  ·  Tab walk  ·  T sun  ·  L look  ·  B boulders  ·  R recipe  ·  H words" };
    draw_text(w - 34.0, h - 30.0, keys, 11.0, #{ color: [ink[0], ink[1], ink[2], 0.55], align: "right", layer: 6, shadow: [0.0, 1.0, 0.0, 0.0, 0.0, 0.4] });
}
