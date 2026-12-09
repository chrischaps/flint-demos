// Cascade's director: the tour, the lift, and every exhibit that moves.
//
// The stations are data (demos/cascade/tour.toml), and so are the machine's
// numbers (demos/cascade/machine.toml, written by tools/build_scene.py). This
// script flies between the stations, plays them on its own clock when left
// alone (autoplay, so a stepped capture draws the same frames every run), and
// does what physics can't do alone: it moves the kinematic bodies (the lift's
// slats, the turntable, the trolley, an anchor, a slider), drives the joint
// motors, spawns the bodies an exhibit throws away, throws the roller
// (apply_impulse), sets the world's gravity on the bench and casts the rays.
//
// One thing physics lacks shapes how it does that: a despawned body stays in
// Rapier and goes on colliding (Flint#1073), so a body is retired instead:
// its collision mask is emptied (it meets nothing), it is hidden, and a step
// later despawned. It falls for ever, still simulated; the bench counts them.
//
// Rhai functions see no script-level variables, so every helper is pure or
// acts only through the engine's functions: what it needs comes in as
// arguments.

// ---------------------------------------------------------------------
//  Small maths
// ---------------------------------------------------------------------

fn pi() { 3.14159265 }
fn rad(d) { d * 3.14159265 / 180.0 }
fn clamp01(x) { if x < 0.0 { 0.0 } else if x > 1.0 { 1.0 } else { x } }
fn ease(x) { let k = clamp01(x); k * k * (3.0 - 2.0 * k) }
fn lerp(a, b, k) { a + (b - a) * k }
fn lerp3(a, b, k) { [lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)] }
fn len3(v) { sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) }
fn sub3(a, b) { [a[0] - b[0], a[1] - b[1], a[2] - b[2]] }
fn num(v) { if type_of(v) == "i64" { v.to_float() } else { v } }
fn vec3(a) { [num(a[0]), num(a[1]), num(a[2])] }
fn fmt1(x) { let r = (x * 10.0).round() / 10.0; `${r}` }
fn fmt2(x) { let r = (x * 100.0).round() / 100.0; `${r}` }
fn fmt3(x) { let r = (x * 1000.0).round() / 1000.0; `${r}` }
fn pad2(i) { if i < 10 { `0${i}` } else { `${i}` } }
// A number in 0..1 from an integer: the same every run
fn hash01(n) { let x = sin(n.to_float() * 12.9898 + 4.1414) * 43758.5453; x - x.floor() }

// ---------------------------------------------------------------------
//  The ring (tools/build_scene.py's place(), slot_deg(), facing())
// ---------------------------------------------------------------------

fn slot_deg(tour, k) { 90.0 - num(k) * 360.0 / num(tour.tour.slots) }

// An exhibit-frame point (x along the ring, y up from the floor, z toward
// the middle) to world
fn place(tour, k, lx, ly, lz) {
    let th = rad(slot_deg(tour, k));
    let r = num(tour.tour.ring);
    let c = vec3(tour.tour.centre);
    let ox = sin(th);
    let oz = cos(th);
    [c[0] + r * ox - lx * cos(th) - lz * ox, ly, c[2] + r * oz + lx * sin(th) - lz * oz]
}

// The same, from the plinth's top: an exhibit's children's own coordinates
fn ex_world(tour, k, lx, ly, lz) { place(tour, k, lx, ly + num(tour.tour.top), lz) }

// An exhibit-frame direction to world
fn ex_dir(tour, k, dx, dy, dz) {
    let th = rad(slot_deg(tour, k));
    [-dx * cos(th) - dz * sin(th), dy, dx * sin(th) - dz * cos(th)]
}

// ---------------------------------------------------------------------
//  A station's camera at u seconds into it: #{ p, a } (position, aim)
// ---------------------------------------------------------------------

fn station_pose(tour, st, u) {
    if st.camera == "pair" {
        let one = ();
        let two = ();
        for s in tour.station { if s.id == st.first { one = s; } if s.id == st.second { two = s; } }
        let sw = num(st.then_at);
        if u < sw { return station_pose(tour, one, u); }
        let to = station_pose(tour, two, u - sw);
        let k = (u - sw) / num(tour.tour.flight);
        if k >= 1.0 { return to; }
        return fly(station_pose(tour, one, sw), to, k);
    }
    if st.camera == "orbit" {
        let c = vec3(st.center);
        let ang = rad(num(st.start_deg) + num(st.deg_per_s) * u);
        let r = num(st.radius);
        return #{ p: [c[0] + r * sin(ang), c[1] + num(st.height), c[2] + r * cos(ang)], a: c };
    }
    if st.camera == "point" {
        let p = vec3(st.from);
        let a = vec3(st.at);
        let d = num(st.drift) * sin(u * 0.16);
        return #{ p: [p[0] + d, p[1], p[2]], a: [a[0] + d * 0.6, a[1], a[2]] };
    }
    // exhibit: stand `dist` in toward the middle, swaying round the plinth
    let sw = rad(num(st.sway) * sin(2.0 * pi() * u / num(st.sway_s)));
    let d = num(st.dist);
    let p = ex_world(tour, st.slot, -d * sin(sw), num(st.eye) - num(tour.tour.top), d * cos(sw));
    let a = ex_world(tour, st.slot, 0.0, num(st.look), if st.contains("look_in") { num(st.look_in) } else { 0.0 });
    #{ p: p, a: a }
}

// Fly from one pose to another: eased, lifted in the middle by how far it goes
fn fly(from, to, k) {
    let e = ease(k);
    let p = lerp3(from.p, to.p, e);
    p[1] += len3(sub3(to.p, from.p)) * 0.10 * sin(pi() * e);
    #{ p: p, a: lerp3(from.a, to.a, e) }
}

// ---------------------------------------------------------------------
//  Bodies made and retired at run time
// ---------------------------------------------------------------------

// A dynamic body under an exhibit's root, placed in its frame and drawn as
// its collider: a box, sphere, capsule or cylinder by its bounds (bounds.shape),
// a convex body by the barrel's model, its hull
fn make_body(name, parent, p, yaw, shape, size, color, settings) {
    let id = spawn_entity(name);
    set_parent(id, parent);
    set_field(id, "transform", "position", p);
    set_field(id, "transform", "rotation", [0.0, yaw, 0.0]);
    if shape == "convex" {
        set_field(id, "model", "asset", "barrel");
        set_field(id, "transform", "scale", [size[0] / 2.0, size[0] / 2.0, size[0] / 2.0]);
    } else {
        set_field(id, "bounds", "min", [-size[0] / 2.0, -size[1] / 2.0, -size[2] / 2.0]);
        set_field(id, "bounds", "max", [size[0] / 2.0, size[1] / 2.0, size[2] / 2.0]);
        set_field(id, "bounds", "shape", shape);
        set_field(id, "collider", "size", size);
    }
    set_field(id, "material", "color", color);
    set_field(id, "material", "roughness", 0.3);
    set_field(id, "collider", "shape", shape);
    for k in settings.keys() {
        if k == "friction" || k == "restitution" || k == "layer" || k == "mask"
            || k == "friction_combine" || k == "restitution_combine" {
            set_field(id, "collider", k, settings[k]);
        } else {
            set_field(id, "rigidbody", k, settings[k]);
        }
    }
    if !settings.contains("body_type") { set_field(id, "rigidbody", "body_type", "dynamic"); }
    id
}

// Take a body out of the world as far as Flint can: it meets nothing from the
// next step on and draws nothing; the caller despawns it a step later
// (despawning at once would leave it in Rapier still colliding, Flint#1073)
fn retire(id) {
    if entity_exists(id) {
        set_collision_mask(id, []);
        set_visible(id, false);
    }
}

// ---------------------------------------------------------------------
//  What the exhibits need worked out
// ---------------------------------------------------------------------

// The dominoes' line in the exhibit's frame: a straight run-up, then an S.
// Returns [#{ x, z, yaw }] spaced `gap` metres along it.
fn domino_line(n, gap) {
    let out = [];
    let x = -2.3;
    let z = -0.35;
    let s_since = gap;
    let dx = 0.01;
    while out.len() < n {
        let k = if x < -1.7 { 0.0 } else { (x + 1.7) * 1.35 };
        let ramp = clamp01((x + 1.7) * 2.0);
        let nz = -0.35 + 0.75 * sin(k) * ramp;
        let step = sqrt(dx * dx + (nz - z) * (nz - z));
        if s_since >= gap {
            let slope = if x < -1.7 { 0.0 } else { 0.75 * cos(k) * 1.35 * ramp };
            // the domino's thin side faces along the line: its local x is the line's direction
            out.push(#{ x: x, z: nz, yaw: -atan2(slope, 1.0) * 180.0 / pi() });
            s_since = 0.0;
        }
        s_since += step;
        z = nz;
        x += dx;
    }
    out
}

// The lacquer the marbles are painted in, by index
fn lacquer(k) {
    let c = [[0.86, 0.24, 0.14], [0.95, 0.63, 0.10], [0.12, 0.58, 0.56], [0.16, 0.27, 0.56], [0.94, 0.90, 0.82], [0.50, 0.20, 0.38]];
    let a = c[k % 6];
    [a[0], a[1], a[2], 1.0]
}

// A bench value as set_field wants it, and as the panel shows it
fn bench_value(b, i) { let v = b.values[i]; if type_of(v) == "string" { v } else { num(v) } }
fn bench_text(b, i) { let v = b.values[i]; if type_of(v) == "string" { `"${v}"` } else { `${num(v)}` } }

// ---------------------------------------------------------------------
//  State
// ---------------------------------------------------------------------

let tour = #{};
let machine = #{};
let stations = [];
let idx = 0;
let st_start = 0.0;
let from_pose = ();
let last_pose = #{ p: [0.0, 6.0, 14.0], a: [0.0, 2.0, 0.0] };
let auto_play = true;
let auto_t = 0.0;
let captions = true;
let walking = false;
let readout = "";
let view_ours = "";           // the debug view this tour turned on (Flint#1859), or ""
let debug_cam = ();
let serial = 0;
let ghosts = 0;               // bodies retired: still in Rapier (Flint#1073)
let retiring = [];            // [id, when]: despawned a moment after retire()
let roots = #{};

// the machine
let slats = [];
let chimes_id = [];
let glow = [];
let laps = 0;
let rung = 0;
let notes = [];               // the last bars rung, newest last
let lap_times = [];

// the exhibits
let roller_round = -1;
let roller_park = 0;          // putting the roller back: 1 kinematic, 2 moved
let last_hit = ();            // the last chime's contact: #{ bar, impulse, x, y, z }
let loudest = 0.0;
let world_g = 9.81;           // the gravity set_gravity last set (the bench changes it)
let thrown = [];              // marbles thrown in walk mode (F)
let shapes_live = [];
let shapes_next = 0.0;
let shapes_n = 0;
let bounce_balls = [];        // #{ id, e, phase, prev, peak }
let bounce_blocks = [];
let bounce_round = -1;
let bounce_start = [];
let dominoes = [];
let dominoes_reset = true;
let dominoes_fallen = 0;
let spring_ball = -1;
let spring_round = -1;
let wall = [];
let wall_reset = true;
let wall_at = [];             // where each block was built
let motor_hist = [];          // [t, target, a0, a1, a2]
let layer_balls = [];         // #{ id, lay }
let layer_round = -1;
let layer_pour = 0;
let layer_counts = #{ red: 0, gold: 0, teal: 0 };
let layer_colour = #{};       // ball id (as text) -> its layer
let layer_open = false;
let ray_hits = [];            // [x, y, z, nx, ny, nz, t]
let ray_lines = [];           // this frame's rays: [ox, oy, oz, hx, hy, hz]
let ray_head = 0.0;
let path = [];
let path_mark = 1;
let path_door_open = false;
let path_door_round = -1;
let path_status = "";
let bench_at = [];
let bench_key = 0;
let bench_bodies = [];        // #{ id, born, note, result, h }
let bench_step = -1;
let bench_touched = false;
let bench_drop = false;

fn on_init() {
    tour = load_data("demos/cascade/tour.toml");
    machine = load_data("demos/cascade/machine.toml");
    stations = tour.station;
    for i in 0..machine.lift.n { slats.push(get_entity(`slat_${pad2(i)}`)); }
    for k in 0..machine.machine.chimes { chimes_id.push(get_entity(`chime_${k}`)); glow.push(0.0); }
    for n in ["bodies", "shapes", "bounce", "dominoes", "joints", "chain", "motors", "layers", "rays", "paths", "bench"] {
        roots[n] = get_entity(`ex_${n}`);
    }
    for b in tour.bench { bench_at.push(b.at.to_int()); }
    // The hall is about 50 m across, and the default spreads three 2048 cascades
    // over 200 m: a wall's shadow came out in stair steps
    set_quality(#{ shadow_distance: 60.0, shadow_cascades: 4, shadow_resolution: 4096 });
}

fn on_event(name, data) {
    if name == "gate" {
        laps += 1;
        lap_times.push(total_time());
        if lap_times.len() > 24 { lap_times.remove(0); }
    }
    if name == "chime" {
        rung += 1;
        let b = data.bar.to_int();
        // as bright as the hit: a marble dropping onto a bar glows it fully,
        // one rolling on from the last bar barely
        glow[b] = max(glow[b], 0.3 + 0.7 * clamp01((data.impulse - 0.01) / 0.05));
        last_hit = data;
        if data.impulse > loudest { loudest = data.impulse; }
        notes.push(b);
        if notes.len() > 16 { notes.remove(0); }
    }
    if name == "tray" || name == "tray_left" {
        let key = data.ball;
        let lay = if layer_colour.contains(key) { layer_colour[key] } else { "" };
        if lay == data.tray {
            if name == "tray" { layer_counts[lay] += 1; } else if layer_counts[lay] > 0 { layer_counts[lay] -= 1; }
        }
    }
    if name == "debug_cam" { debug_cam = data.cam; }
}

fn on_update() {
    let t = total_time();
    let dt = delta_time();
    let hold = num(tour.tour.hold);
    let flight = num(tour.tour.flight);
    let want = -1;

    // --- Outside: a timeline picks a station, captions off for stills ---
    let e = expression();
    if e.contains("captions") { captions = e.captions; }
    if e.contains("station") && e.station.to_int() - 1 != idx {
        auto_play = false;
        want = e.station.to_int() - 1;
    }
    let cut = e.contains("cut") && e.cut;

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
    if is_action_just_pressed("walk") {
        walking = !walking;
        auto_play = false;
        if !walking {
            let p = get_camera_position();
            let d = get_camera_direction();
            last_pose = #{ p: [p.x, p.y, p.z], a: [p.x + d.x * 5.0, p.y + d.y * 5.0, p.z + d.z * 5.0] };
            want = idx;
        }
    }
    let act = !walking && is_action_just_pressed("act");
    if walking && is_action_just_pressed("throw") {
        let p = get_camera_position();
        let d = get_camera_direction();
        serial += 1;
        let id = spawn_entity(`thrown_${serial}`);
        set_field(id, "transform", "position", [p.x + d.x * 0.5, p.y + d.y * 0.5, p.z + d.z * 0.5]);
        set_field(id, "bounds", "min", [-0.11, -0.11, -0.11]);
        set_field(id, "bounds", "max", [0.11, 0.11, 0.11]);
        set_field(id, "bounds", "shape", "sphere");
        set_field(id, "material", "color", lacquer(serial));
        set_field(id, "material", "roughness", 0.18);
        set_field(id, "collider", "shape", "sphere");
        set_field(id, "collider", "size", [0.22, 0.22, 0.22]);
        set_field(id, "rigidbody", "body_type", "dynamic");
        set_field(id, "rigidbody", "mass", 0.3);
        set_field(id, "rigidbody", "ccd", true);
        // thrown in the frame it is made: the push lands after the step makes the body
        set_velocity(id, d.x * 11.0, d.y * 11.0 + 1.5, d.z * 11.0);
        thrown.push([id, t]);
        if thrown.len() > 16 { let old = thrown.remove(0); retire(old[0]); retiring.push([old[0], t]); ghosts += 1; }
    }
    let reset = is_action_just_pressed("reset");

    // --- Autoplay's clock ---
    if auto_play {
        auto_t += dt;
        let a = (auto_t / hold).floor().to_int() % stations.len();
        if a != idx { want = a; }
    }

    // --- Going to a station: fly from wherever the camera is ---
    let entered = false;
    if want != -1 {
        let n = stations.len();
        idx = ((want % n) + n) % n;
        st_start = t;
        from_pose = if cut { () } else { last_pose };
        entered = true;
    }
    let st = stations[idx];
    let u = t - st_start;
    let here = st.id;

    // --- The camera ---
    if !walking {
        let pose = station_pose(tour, st, u);
        if from_pose != () && u < flight { pose = fly(from_pose, pose, u / flight); }
        if debug_cam != () { pose = #{ p: [debug_cam[0], debug_cam[1], debug_cam[2]], a: [debug_cam[3], debug_cam[4], debug_cam[5]] }; }
        set_camera_position(pose.p[0], pose.p[1], pose.p[2]);
        set_camera_target(pose.a[0], pose.a[1], pose.a[2]);
        last_pose = pose;
    }

    // --- A station's debug view: on as the camera lands, off as it leaves.
    //     One already on (F3, --debug-mode) is the viewer's, left as it is ---
    let view = if st.contains("view") && !walking && u >= flight { st.view } else { "" };
    if view_ours != "" && view_ours != view { show_debug_view(view_ours, false); view_ours = ""; }
    if view != "" && view_ours == "" && !debug_view_shown(view) { show_debug_view(view, true); view_ours = view; }

    // --- Retired bodies leave the world once a physics step has seen them go ---
    let still = [];
    for r in retiring { if t - r[1] > 0.1 { despawn_entity(r[0]); } else { still.push(r); } }
    retiring = still;

    // =================================================================
    //  The machine (always running)
    // =================================================================
    let lift = machine.lift;
    let ph = (t / num(lift.period)) % 1.0;
    let a = ease((ph - 0.05) / 0.4) - ease((ph - 0.55) / 0.4);
    for i in 0..slats.len() {
        let up = if i % 2 == 0 { a } else { 1.0 - a };
        let x = num(lift.x0) + i.to_float() * num(lift.w);
        set_position(slats[i], x, num(lift.base) + i.to_float() * num(lift.h) + up * num(lift.travel) - num(lift.slat_h) / 2.0, 0.0);
    }
    for k in 0..chimes_id.len() {
        if glow[k] > 0.0 {
            glow[k] = max(glow[k] - dt * 2.2, 0.0);
            let g = glow[k] * glow[k];
            set_field(chimes_id[k], "material", "emissive", [3.2 * g, 2.0 * g, 0.7 * g]);
        }
    }

    // =================================================================
    //  Bodies: the turntable turns, the crate breathes (always running)
    // =================================================================
    set_rotation(get_entity("bodies_turntable"), 0.0, t * 24.0, 0.0);
    let crate_scale = 1.0 + 0.32 * sin(t * 0.8);
    set_scale(get_entity("bodies_crate"), crate_scale, crate_scale, crate_scale);
    let roller = get_entity("bodies_roller");
    let rp = get_position(roller);
    // put back on its ramp (R, or if it ever leaves the exhibit): made
    // kinematic, moved, then dynamic again, a frame each (Flint#1773)
    if roller_park == 2 { set_field(roller, "rigidbody", "body_type", "dynamic"); roller_park = 0; }
    if roller_park == 1 { set_position(roller, 1.1, 0.5, 0.8); roller_park = 2; }
    let lost = rp.y < -0.2 || rp.x < 0.7 || rp.x > 4.3 || abs(rp.z - 0.8) > 0.4;
    if roller_park == 0 && ((here == "bodies" && reset) || lost) {
        set_field(roller, "rigidbody", "body_type", "kinematic");
        roller_park = 1;
    }
    if here == "bodies" && roller_park == 0 {
        let round = (u / 8.0).floor().to_int();
        // in the valley under the arch: kicked back up the left ramp (the
        // exhibit's -x) as hard as it takes to reach the top, so it rolls
        // down, through the arch and up the other side
        // (a round that comes while it's still up the ramp passes without one)
        if entered || round != roller_round || act {
            roller_round = round;
            if rp.x > 1.8 {
                let d = ex_dir(tour, 0, -1.0, 0.0, 0.0);
                let k = num(tour.tour.roller_impulse);
                apply_impulse(roller, d[0] * k, d[1] * k, d[2] * k);
            }
        }
    }

    // =================================================================
    //  Shapes: one dropped down the chute every 2 s while it's on screen
    // =================================================================
    let kinds = ["box", "sphere", "capsule", "cylinder", "convex"];
    if here == "shapes" {
        if entered || reset {
            for b in shapes_live { retire(b); retiring.push([b, t]); ghosts += 1; }
            shapes_live = [];
            shapes_next = t + 0.6;
        }
        if act { shapes_next = t; }
        if t >= shapes_next {
            let kind = kinds[shapes_n % 5];
            let size = if kind == "box" { [0.3, 0.3, 0.3] } else if kind == "sphere" { [0.32, 0.32, 0.32] }
                else if kind == "capsule" { [0.2, 0.5, 0.2] } else if kind == "cylinder" { [0.3, 0.26, 0.3] } else { [0.36, 0.36, 0.36] };
            serial += 1;
            let id = make_body(`shape_${serial}`, roots.shapes, [-2.2, 2.0, -0.1 + 0.3 * (hash01(serial) - 0.5)],
                hash01(serial + 7) * 90.0, kind, size, lacquer(shapes_n), #{ friction: 0.5, restitution: 0.2, mass: 1.0 });
            shapes_live.push(id);
            shapes_n += 1;
            shapes_next = t + 2.0;
            if shapes_live.len() > 12 { let old = shapes_live.remove(0); retire(old); retiring.push([old, t]); ghosts += 1; }
        }
    }

    // =================================================================
    //  Bounce and grip: balls and blocks set out again every 7 s
    // =================================================================
    if here == "bounce" {
        let round = (u / 7.0).floor().to_int();
        if entered || round != bounce_round || act || reset {
            bounce_round = round;
            for b in bounce_balls { retire(b.id); retiring.push([b.id, t]); ghosts += 1; }
            for b in bounce_blocks { retire(b); retiring.push([b, t]); ghosts += 1; }
            bounce_balls = [];
            bounce_blocks = [];
            bounce_start = [];
            let es = [0.0, 0.25, 0.5, 0.75, 0.95];
            for i in 0..5 {
                serial += 1;
                let x = -2.6 + i.to_float() * 0.75;
                let id = make_body(`bounce_${serial}`, roots.bounce, [x, 2.8, -0.6], 0.0, "sphere", [0.26, 0.26, 0.26],
                    [0.92, 0.88, 0.8, 1.0], #{ restitution: es[i], restitution_combine: "max", friction: 0.4 });
                bounce_balls.push(#{ id: id, e: es[i], phase: 0, prev: 2.8, peak: 0.0 });
            }
            let mus = [0.3, 0.38, 0.44, 0.7];
            let c = cos(rad(25.0));
            let sn = sin(rad(25.0));
            for i in 0..4 {
                serial += 1;
                // on the slope's surface, 0.8 m up it (away, toward -z) from its middle
                let along = 1.0;
                let off = 0.04 + 0.15 + 0.005;
                let p = [0.95 + i.to_float() * 0.6, 0.62 + along * sn + off * c, -0.25 - along * c + off * sn];
                let id = make_body(`grip_${serial}`, roots.bounce, p, 0.0, "box", [0.3, 0.3, 0.3], lacquer(i + 1),
                    #{ friction: mus[i], friction_combine: "max", restitution: 0.0, mass: 1.0 });
                set_field(id, "transform", "rotation", [25.0, 0.0, 0.0]);
                bounce_blocks.push(id);
                bounce_start.push(p);
            }
        }
        // each ball's first bounce: how high it came back
        for i in 0..bounce_balls.len() {
            let b = bounce_balls[i];
            let y = get_position(b.id).y;
            if b.phase == 0 && y > b.prev && b.prev < 1.0 { b.phase = 1; b.peak = y; }
            else if b.phase == 1 { if y > b.peak { b.peak = y; } if y < b.peak - 0.01 { b.phase = 2; } }
            b.prev = y;
            bounce_balls[i] = b;
        }
    }

    // =================================================================
    //  Dominoes: a line stood up on entry (and on R), the hammer swung
    // =================================================================
    let hammer = get_entity("dominoes_hammer");
    if here == "dominoes" {
        if entered || reset || act { dominoes_reset = true; }
        if dominoes_reset {
            dominoes_reset = false;
            if !entered { st_start = t - flight; }
            for d in dominoes { retire(d); retiring.push([d, t]); ghosts += 1; }
            dominoes = [];
            let line = domino_line(32, 0.19);
            for i in 0..line.len() {
                serial += 1;
                let p = line[i];
                dominoes.push(make_body(`domino_${serial}`, roots.dominoes, [p.x, 0.181, p.z], p.yaw, "box",
                    [0.05, 0.36, 0.18], lacquer(i * 6 / 32), #{ friction: 0.45, restitution: 0.05, mass: 0.2 }));
            }
        }
        let uu = t - st_start;
        set_joint_target(hammer, if uu < flight + 0.8 { -55.0 } else { 28.0 });
        dominoes_fallen = 0;
        for d in dominoes {
            let r = get_rotation(d);
            // tipped: its up axis more than 30 degrees from up
            if cos(rad(r.x)) * cos(rad(r.z)) < 0.866 { dominoes_fallen += 1; }
        }
    } else {
        set_joint_target(hammer, -55.0);
    }

    // =================================================================
    //  Joints: the rope's anchor circles; a ball dropped on the spring
    // =================================================================
    // the crank turns; the anchor is at its tip (a y turn of -a puts local +x at (cos a, sin a) in x, z)
    let crank = t * 1.7;
    set_rotation(get_entity("joints_crank"), 0.0, -crank * 180.0 / pi(), 0.0);
    set_position(get_entity("joints_rope_anchor"), 0.75 + 0.32 * cos(crank), 2.45, -0.4 + 0.32 * sin(crank));
    if here == "joints" {
        let round = (u / 6.0).floor().to_int();
        if entered || round != spring_round || act {
            spring_round = round;
            if spring_ball != -1 { retire(spring_ball); retiring.push([spring_ball, t]); ghosts += 1; }
            serial += 1;
            spring_ball = make_body(`spring_ball_${serial}`, roots.joints, [-0.55, 2.0, -0.4], 0.0, "sphere",
                [0.24, 0.24, 0.24], lacquer(4), #{ restitution: 0.3, mass: 2.0 });
        }
    }

    // =================================================================
    //  Chain: a wall built on entry (and R), the trolley run at it
    // =================================================================
    let trolley = get_entity("chain_trolley");
    let tx = -1.6;
    if here == "chain" {
        if entered || reset || act { wall_reset = true; }
        if wall_reset {
            wall_reset = false;
            if !entered { st_start = t - flight; }
            for b in wall { retire(b); retiring.push([b, t]); ghosts += 1; }
            wall = [];
            wall_at = [];
            for row in 0..10 {
                for col in 0..3 {
                    serial += 1;
                    let z = -0.6 + (col.to_float() - 1.0) * 0.31;
                    wall.push(make_body(`brick_${serial}`, roots.chain, [0.95, 0.12 + row.to_float() * 0.241, z], 0.0, "box",
                        [0.3, 0.24, 0.3], lacquer((row + col) % 6), #{ friction: 0.7, restitution: 0.0, mass: 0.4 }));
                    wall_at.push([0.95, 0.12 + row.to_float() * 0.241, z]);
                }
            }
        }
        let uu = t - st_start - flight;
        // wait, draw back, then run forward: the ball lags, then swings through
        tx = -1.6 - 0.7 * ease(uu / 1.6) + 2.1 * ease((uu - 2.2) / 1.1);
    }
    set_position(trolley, tx, 3.27, -0.6);

    // =================================================================
    //  Motors: one target, three stiffnesses
    // =================================================================
    let target = if (t / 5.0).floor().to_int() % 2 == 0 { 55.0 * sin(t * 1.4) }
        else if (t / 1.25).floor().to_int() % 2 == 0 { 45.0 } else { -45.0 };
    let arms = [];
    for i in 0..3 { let id = get_entity(`motors_arm_${i}`); set_joint_target(id, target); arms.push(id); }
    if here == "motors" || motor_hist.len() == 0 {
        let row = [t, target];
        for id in arms { let j = get_joint_position(id); row.push(if j == () { 0.0 } else { j }); }
        motor_hist.push(row);
        if motor_hist.len() > 300 { motor_hist.remove(0); }
    }

    // =================================================================
    //  Layers: a pour of 45 balls every 16 s, sorted by the grates
    // =================================================================
    let top_grate = get_entity("layers_grate_red");
    if here == "layers" {
        if is_action_just_pressed("layer") {
            layer_open = !layer_open;
            set_collision_mask(top_grate, if layer_open { [] } else { ["red"] });
            set_field(top_grate, "material", "opacity", if layer_open { 0.15 } else { 0.55 });
        }
        let round = (u / 16.0).floor().to_int();
        if entered || round != layer_round || reset {
            layer_round = round;
            if reset { st_start = t; layer_round = 0; }
            for b in layer_balls { retire(b.id); retiring.push([b.id, t]); ghosts += 1; }
            layer_balls = [];
            layer_colour = #{};
            layer_counts = #{ red: 0, gold: 0, teal: 0 };
            layer_pour = 0;
        }
        let uu = (t - st_start) % 16.0;
        let lays = ["red", "gold", "teal"];
        let cols = [[0.86, 0.24, 0.14, 1.0], [0.95, 0.63, 0.10, 1.0], [0.12, 0.58, 0.56, 1.0]];
        while layer_pour < 45 && uu > 0.4 + layer_pour.to_float() * 0.2 {
            serial += 1;
            let k = (hash01(layer_pour * 3 + 1) * 3.0).floor().to_int() % 3;
            let p = [(hash01(layer_pour * 5 + 2) - 0.5) * 1.4, 2.85, (hash01(layer_pour * 7 + 3) - 0.5) * 0.9];
            let id = make_body(`sieve_${serial}`, roots.layers, p, 0.0, "sphere", [0.16, 0.16, 0.16], cols[k],
                #{ layer: lays[k], restitution: 0.3, friction: 0.3, mass: 0.1 });
            layer_balls.push(#{ id: id, lay: lays[k] });
            layer_colour[`sieve_${serial}`] = lays[k];
            layer_pour += 1;
        }
    }

    // =================================================================
    //  Rays: 64 a frame from a turning head (only while it's on screen)
    // =================================================================
    ray_head += dt * 90.0;
    set_rotation(get_entity("rays_head"), 0.0, ray_head, 0.0);
    set_position(get_entity("rays_slider"), 2.0 * sin(t * 0.55), 0.25, -1.3);
    ray_lines = [];
    if here == "rays" {
        let o = ex_world(tour, 8, 0.0, 0.9, 0.0);
        for fan in 0..4 {
            let az = rad(ray_head + fan.to_float() * 90.0);
            for i in 0..16 {
                let el = rad(-38.0 + i.to_float() * 3.2);
                let d = ex_dir(tour, 8, cos(el) * sin(az), sin(el), cos(el) * cos(az));
                let hit = raycast(o[0], o[1], o[2], d[0], d[1], d[2], 6.0);
                if hit != () {
                    ray_lines.push([o[0], o[1], o[2], hit.point_x, hit.point_y, hit.point_z]);
                    ray_hits.push([hit.point_x, hit.point_y, hit.point_z, hit.normal_x, hit.normal_y, hit.normal_z, t]);
                }
            }
        }
        while ray_hits.len() > 1400 || (ray_hits.len() > 0 && t - ray_hits[0][6] > 2.0) { ray_hits.remove(0); }
    }

    // =================================================================
    //  Paths: the walker goes mark to mark; the door opens and shuts
    // =================================================================
    let walker = get_entity("paths_walker");
    let door = get_entity("paths_door");
    // Every 8 s the door turns sensor (open) or solid; the grid bakes again
    // only the columns round it, so the next find_path costs a millisecond or
    // two, and the walker walks whichever station is on screen
    {
        let door_round = (t / 8.0).floor().to_int();
        if door_round != path_door_round {
            path_door_round = door_round;
            path_door_open = door_round % 2 == 1;
            set_field(door, "collider", "is_sensor", path_door_open);
            set_field(door, "material", "opacity", if path_door_open { 0.2 } else { 1.0 });
            path = [];
        }
        if path.len() == 0 {
            let p = get_world_position(walker);
            let marks = [[-2.6, -1.2], [2.7, 1.2], [2.7, -1.3], [-2.6, 1.3]];
            let m = marks[path_mark];
            let to = ex_world(tour, 9, m[0], 0.0, m[1]);
            path = find_path(p.x, p.y, p.z, to[0], to[1], to[2], #{ radius: 0.16, height: 0.6, step: 0.1, cell: 0.08 });
            path_status = if path.len() == 0 { "no way" } else { `${path.len()} points` };
        }
        if path.len() > 0 {
            let step = move_along_path(walker, path, 0.8);
            if step.arrived { path_mark = (path_mark + 1) % 4; path = []; }
        }
    }

    // =================================================================
    //  The bench
    // =================================================================
    let benches = tour.bench;
    let nb = benches.len();
    if here == "bench" {
        if entered { bench_step = -1; }
        if is_action_just_pressed("bench_up") { bench_key = (bench_key + nb - 1) % nb; bench_touched = true; }
        if is_action_just_pressed("bench_down") { bench_key = (bench_key + 1) % nb; bench_touched = true; }
        if is_action_just_pressed("bench_more") && bench_at[bench_key] < benches[bench_key].values.len() - 1 { bench_at[bench_key] += 1; bench_touched = true; }
        if is_action_just_pressed("bench_less") && bench_at[bench_key] > 0 { bench_at[bench_key] -= 1; bench_touched = true; }
        if act { bench_drop = true; bench_touched = true; }
        if reset { for i in 0..nb { bench_at[i] = benches[i].at.to_int(); } bench_touched = true; }
        // until you touch it, the bench walks its own list of drops
        if !bench_touched && u > flight {
            let steps = tour.bench_demo.steps;
            // [seconds in, key, value's index, drop?]: every step whose time has come
            while bench_step + 1 < steps.len() && u >= num(steps[bench_step + 1][0]) {
                bench_step += 1;
                let step = steps[bench_step];
                for i in 0..nb { if benches[i].key == step[1] { bench_key = i; bench_at[i] = step[2].to_int(); } }
                if step[3] { bench_drop = true; }
            }
        }
    }
    if bench_drop {
        bench_drop = false;
        let v = #{};
        for i in 0..nb { v[benches[i].key] = bench_value(benches[i], bench_at[i]); }
        if !v.contains("ccd") { v.ccd = false; }
        if !v.contains("gravity") { v.gravity = 9.81; }
        let sz = v.size;
        let size = if v.shape == "capsule" { [sz * 0.6, sz * 1.4, sz * 0.6] } else { [sz, sz, sz] };
        serial += 1;
        let id = make_body(`bench_${serial}`, roots.bench, [0.4, v.height, 0.0], 30.0, v.shape, size, lacquer(serial),
            #{ restitution: v.restitution, friction: v.friction, mass: v.mass, linear_damping: v.linear_damping,
               gravity_scale: v.gravity_scale, ccd: v.ccd, restitution_combine: "max", friction_combine: "max" });
        let note = `${v.shape} ${v.size} m from ${v.height} m · e ${v.restitution} · mu ${v.friction} · ${v.mass} kg · damping ${v.linear_damping} · x${v.gravity_scale} of g ${v.gravity}`;
        if v.ccd { note += " · ccd"; }
        bench_bodies.push(#{ id: id, born: t, note: note, result: "falling", h: v.height });
        // one at a time: drops landing on each other stacked up and pounded through the pane
        if bench_bodies.len() > 1 { let old = bench_bodies.remove(0); retire(old.id); retiring.push([old.id, t]); ghosts += 1; }
    }
    // The world's gravity is the bench's while it's on screen, Earth's elsewhere
    let g = 9.81;
    if here == "bench" { for i in 0..nb { if benches[i].key == "gravity" { g = num(bench_value(benches[i], bench_at[i])); } } }
    if g != world_g { world_g = g; set_gravity(0.0, -g, 0.0); }
    // what became of each drop: through the pane (its top is 1.21 m up), or
    // at rest on it or on the pad, by get_velocity
    for i in 0..bench_bodies.len() {
        let b = bench_bodies[i];
        if entity_exists(b.id) && b.result != "through the glass" {
            let y = get_position(b.id).y;
            let v = get_velocity(b.id);
            let speed = if v == () { 0.0 } else { len3([v.x, v.y, v.z]) };
            if b.h > 1.3 && y < 1.1 { b.result = "through the glass"; }
            else if t - b.born > 0.4 && speed < 0.05 { b.result = if y > 1.2 { "at rest on the glass" } else { "at rest on the pad" }; }
            else if t - b.born > 0.2 { b.result = `${fmt1(speed)} m/s`; }
        }
        bench_bodies[i] = b;
    }

    // =================================================================
    //  The live readout
    // =================================================================
    readout = "";
    if here == "cascade" {
        let rate = if lap_times.len() > 2 { (lap_times.len() - 1).to_float() / (lap_times[lap_times.len() - 1] - lap_times[0]) * 60.0 } else { 0.0 };
        readout = `${laps} laps  ·  ${rung} chimes rung  ·  ${fmt1(rate)} marbles a minute through the gate`;
    } else if here == "contacts" {
        let names = ["A", "C", "D", "E", "G", "a", "c", "d"];
        let s = "";
        for b in notes { s += names[b] + " "; }
        readout = `on_collision ${rung}  ·  on_trigger_enter ${laps}  ·  ${s}`;
        if last_hit != () { readout += ` ·  last hit ${fmt3(last_hit.impulse)} N·s (loudest ${fmt3(loudest)})`; }
    } else if here == "bodies" {
        let v = get_velocity(roller);
        let speed = if v == () { 0.0 } else { len3([v.x, v.y, v.z]) };
        readout = `turntable ${(t * 24.0 % 360.0).round().to_int()} degrees  ·  crate scale ${fmt2(crate_scale)}  ·  roller ${fmt1(speed)} m/s (get_velocity)`;
    } else if here == "shapes" {
        readout = `${shapes_n} dropped  ·  next: ${kinds[shapes_n % 5]}  ·  Space drops it now`;
    } else if here == "bounce" {
        let r = "bounce/drop vs e²: ";
        for b in bounce_balls {
            // heights of the ball's bottom over the pad's top (0.08 m): dropped from 2.59 m
            r += if b.phase >= 1 { `${fmt2((b.peak - 0.21) / 2.59)}/${fmt2(b.e * b.e)}  ` } else { "-  " };
        }
        r += " ·  slid";
        for i in 0..bounce_blocks.len() {
            let q = get_position(bounce_blocks[i]);
            r += ` ${fmt1(len3(sub3([q.x, q.y, q.z], bounce_start[i])))}`;
        }
        readout = r + " m";
    } else if here == "dominoes" {
        readout = `${dominoes_fallen} of ${dominoes.len()} down (get_rotation)  ·  hammer at ${fmt1(get_joint_position(hammer) ?? 0.0)} degrees`;
    } else if here == "joints" {
        let jp = get_joint_position(get_entity("joints_spring_plate"));
        let jh = get_joint_position(get_entity("joints_hinge_bob"));
        readout = `hinge ${fmt1(jh ?? 0.0)} degrees  ·  slider ${fmt2(jp ?? 0.0)} m  ·  get_joint_position`;
    } else if here == "chain" {
        let down = 0;
        for i in 0..wall.len() {
            let q = get_position(wall[i]);
            if len3(sub3([q.x, q.y, q.z], wall_at[i])) > 0.2 { down += 1; }
        }
        readout = `trolley at x ${fmt2(tx)} m  ·  ${down} of ${wall.len()} blocks knocked from the wall`;
    } else if here == "motors" {
        let last = motor_hist[motor_hist.len() - 1];
        readout = `target ${fmt1(last[1])}  ·  stiff ${fmt1(last[2])}  ·  medium ${fmt1(last[3])}  ·  soft ${fmt1(last[4])} degrees`;
    } else if here == "layers" {
        readout = `in their trays: red ${layer_counts.red}  ·  gold ${layer_counts.gold}  ·  teal ${layer_counts.teal}  of ${layer_balls.len()} poured`;
        if layer_open { readout += "  ·  top grate open: mask []"; }
    } else if here == "rays" {
        readout = `${ray_lines.len()} of 64 rays hit this frame  ·  ${ray_hits.len()} points in the last 2 s`;
    } else if here == "paths" {
        readout = `door ${if path_door_open { "open (a sensor)" } else { "shut (solid)" }}  ·  to mark ${path_mark + 1}: ${path_status}`;
    } else if here == "seen" {
        let part = if u < num(st.then_at) { "the machine" } else { "four joints" };
        readout = if debug_view_shown(st.view) {
            `${part}  ·  show_debug_view("${st.view}", true) as the camera landed  ·  off as it leaves`
        } else { `${part}  ·  the view comes on as the camera lands` };
    } else if here == "bench" {
        if bench_bodies.len() > 0 {
            let b = bench_bodies[bench_bodies.len() - 1];
            readout = `${b.note}  ·  ${b.result}`;
        } else { readout = "Space drops one"; }
    }
}

// ---------------------------------------------------------------------
//  The frame: world lines, the station's words, where the tour is
// ---------------------------------------------------------------------

fn on_draw_ui() {
    if stations.len() == 0 { return; }
    let w = screen_width();
    let h = screen_height();
    let t = total_time();
    let st = stations[idx];
    let u = t - st_start;
    let flight = num(tour.tour.flight);
    let here = st.id;

    // --- In the world: the rays, the path ---
    if here == "rays" {
        for l in ray_lines {
            draw_line_3d(l[0], l[1], l[2], l[3], l[4], l[5], 0.98, 0.55, 0.32, 0.22, 1.0);
        }
        for p in ray_hits {
            let a = 1.0 - clamp01((t - p[6]) / 2.0);
            draw_line_3d(p[0], p[1], p[2], p[0] + p[3] * 0.07, p[1] + p[4] * 0.07, p[2] + p[5] * 0.07, 1.0, 0.86, 0.55, a, 2.0);
        }
    }
    if here == "paths" && path.len() > 1 {
        for i in 0..path.len() - 1 {
            let a = path[i];
            let b = path[i + 1];
            draw_line_3d(a.x, a.y + 0.02, a.z, b.x, b.y + 0.02, b.z, 0.16, 0.27, 0.56, 0.9, 3.0);
        }
    }

    if !captions { return; }
    let ink = [0.97, 0.94, 0.88];
    let brass = [0.95, 0.74, 0.42];
    let shadow = [0.0, 1.0, 0.0, 0.0, 0.0, 0.55];

    draw_text(32.0, 26.0, "C A S C A D E", 15.0, #{ color: [ink[0], ink[1], ink[2], 0.92], layer: 6, spacing: 1.0, shadow: shadow });
    draw_text(32.0, 46.0, "the physics package  ·  every body simulated live by Rapier through Flint", 11.0,
        #{ color: [ink[0], ink[1], ink[2], 0.75], layer: 6, shadow: shadow });

    // The words fade in once the flight lands
    let a = if walking { 0.0 } else { ease((u - flight * 0.6) / 1.0) };
    if a > 0.0 {
        let lines = st.lines;
        let panel_h = 76.0 + 20.0 * lines.len().to_float() + 26.0;
        let y0 = h - panel_h - 34.0;
        draw_rect(0.0, y0 - 18.0, w * 0.6, panel_h + 52.0,
            #{ color: [0.07, 0.05, 0.04, 0.62 * a], rounding: [0.0, 18.0, 0.0, 0.0], layer: 4 });
        draw_text(34.0, y0, `${pad2(idx + 1)}  /  ${stations.len()}`, 11.0, #{ color: [brass[0], brass[1], brass[2], 0.95 * a], layer: 6, spacing: 1.5 });
        draw_text(34.0, y0 + 16.0, st.title, 30.0, #{ color: [ink[0], ink[1], ink[2], a], layer: 6 });
        let y = y0 + 60.0;
        for line in lines {
            draw_text(34.0, y, line, 14.5, #{ color: [ink[0], ink[1], ink[2], 0.88 * a], layer: 6 });
            y += 20.0;
        }
        if readout != "" {
            draw_line(34.0, y + 8.0, 70.0, y + 8.0, #{ color: [brass[0], brass[1], brass[2], 0.85 * a], thickness: 1.5, layer: 6 });
            draw_text(34.0, y + 16.0, readout, 12.0, #{ color: [0.98, 0.86, 0.66, 0.96 * a], font: "monospace", layer: 6 });
        }
    }

    // --- The motors' plot, top right ---
    if here == "motors" && a > 0.0 && motor_hist.len() > 2 {
        let pw = 420.0;
        let ph = 170.0;
        let px = w - pw - 34.0;
        let py = 80.0;
        draw_rect(px - 12.0, py - 12.0, pw + 24.0, ph + 40.0, #{ color: [0.07, 0.05, 0.04, 0.62 * a], rounding: [12.0, 12.0, 12.0, 12.0], layer: 4 });
        draw_line(px, py + ph / 2.0, px + pw, py + ph / 2.0, #{ color: [ink[0], ink[1], ink[2], 0.2 * a], layer: 5 });
        let n = motor_hist.len();
        let t0 = motor_hist[0][0];
        let span = max(motor_hist[n - 1][0] - t0, 0.5);
        let cols = [[0.98, 0.95, 0.88], [0.12, 0.70, 0.66], [0.98, 0.70, 0.18], [0.92, 0.32, 0.22]];
        for c in 0..4 {
            for i in 1..n {
                let p0 = motor_hist[i - 1];
                let p1 = motor_hist[i];
                let x0 = px + (p0[0] - t0) / span * pw;
                let x1 = px + (p1[0] - t0) / span * pw;
                let y0 = py + ph / 2.0 - p0[c + 1] / 100.0 * ph / 2.0;
                let y1 = py + ph / 2.0 - p1[c + 1] / 100.0 * ph / 2.0;
                draw_line(x0, y0, x1, y1, #{ color: [cols[c][0], cols[c][1], cols[c][2], if c == 0 { 0.5 * a } else { 0.95 * a }], thickness: if c == 0 { 1.0 } else { 2.0 }, layer: 6 });
            }
        }
        draw_text(px, py + ph + 8.0, "target   stiffness 800   90   30", 11.0, #{ color: [ink[0], ink[1], ink[2], 0.7 * a], font: "monospace", layer: 6 });
    }

    // --- The bench's keys and values, top right ---
    if here == "bench" && a > 0.0 {
        let nb = tour.bench.len();
        let x = w - 330.0;
        let y = 110.0;
        draw_rect(x - 16.0, y - 14.0, 300.0, 22.0 * nb.to_float() + 56.0,
            #{ color: [0.07, 0.05, 0.04, 0.62 * a], rounding: [12.0, 12.0, 12.0, 12.0], layer: 4 });
        for i in 0..nb {
            let b = tour.bench[i];
            let on = i == bench_key;
            let col = if on { [brass[0], brass[1], brass[2], a] } else { [ink[0], ink[1], ink[2], 0.7 * a] };
            let yy = y + 22.0 * i.to_float();
            draw_text(x, yy, if on { `> ${b.key}` } else { `  ${b.key}` }, 12.0, #{ color: col, font: "monospace", layer: 6 });
            draw_text(x + 268.0, yy, bench_text(b, bench_at[i]), 12.0, #{ color: col, font: "monospace", align: "right", layer: 6 });
        }
        draw_text(x, y + 22.0 * nb.to_float() + 8.0, `${ghosts} retired bodies still simulated (#1073)`, 11.0,
            #{ color: [ink[0], ink[1], ink[2], 0.55 * a], font: "monospace", layer: 6 });
    }

    // --- Labels on the exhibits ---
    if a > 0.0 {
        let labels = [];
        if here == "bodies" {
            labels = [["static", 2.55, 1.35, 0.0], ["kinematic", -0.9, 0.75, 0.0], ["kinematic: set_scale", 1.1, 1.35, -0.9], ["dynamic", 1.8, 0.75, 0.8]];
        } else if here == "bounce" {
            let es = ["0", "0.25", "0.5", "0.75", "0.95"];
            for i in 0..5 { labels.push([`e ${es[i]}`, -2.6 + i.to_float() * 0.75, 0.25, -0.2]); }
            let mus = ["0.3", "0.38", "0.44", "0.7"];
            for i in 0..4 { labels.push([mus[i], 0.95 + i.to_float() * 0.6, 1.5, -0.95]); }
            labels.push(["friction", 1.85, 1.85, -1.2]);
        } else if here == "motors" {
            labels = [["stiffness 800", -1.9, 0.0, 0.2], ["90", 0.0, 0.0, 0.2], ["30", 1.9, 0.0, 0.2]];
        } else if here == "layers" {
            labels = [[`red ${layer_counts.red}`, 1.55, 2.15, 0.7], [`gold ${layer_counts.gold}`, -1.55, 1.4, 0.7], [`teal ${layer_counts.teal}`, 1.55, 0.65, 0.7]];
        } else if here == "joints" {
            labels = [["hinge", -1.9, 2.85, -0.2], ["prismatic", -0.55, 2.85, -0.2], ["spherical", 0.75, 2.85, -0.2], ["fixed", 2.0, 2.85, -0.2]];
        }
        if labels.len() > 0 {
            let k = st.slot;
            for l in labels {
                let p = ex_world(tour, k, l[1], l[2], l[3]);
                draw_world_text(p[0], p[1], p[2], l[0], 13.0, #{ color: [ink[0], ink[1], ink[2], 0.95 * a], align: "center", shadow: shadow });
            }
        }
    }

    // --- Where the tour is: a tick a station, autoplay's progress ---
    let n = stations.len();
    let tick = 16.0;
    let x0 = w - 34.0 - n.to_float() * (tick + 5.0);
    let hold = num(tour.tour.hold);
    for i in 0..n {
        let x = x0 + i.to_float() * (tick + 5.0);
        let on = i == idx;
        draw_rect(x, 30.0, tick, 3.0, #{ color: [ink[0], ink[1], ink[2], if on { 0.45 } else { 0.25 }], layer: 6 });
        if on {
            let k = if auto_play { clamp01(u / hold) } else { 1.0 };
            draw_rect(x, 30.0, tick * k, 3.0, #{ color: [brass[0], brass[1], brass[2], 0.95], layer: 7 });
        }
    }
    let mode = if walking { "walking  ·  Tab returns to the tour" } else if auto_play { "autoplay  ·  P holds it" } else { "held  ·  P plays on" };
    draw_text(w - 34.0, 42.0, mode, 11.0, #{ color: [ink[0], ink[1], ink[2], 0.7], align: "right", layer: 6, shadow: shadow });

    let keys = if walking { "WASD walk  ·  mouse look  ·  Space jump  ·  F throw a marble  ·  walk into things to push them  ·  Tab back" }
        else if here == "bench" { "Up, Down  key  ·  -, =  value  ·  Space drop  ·  R reset  ·  Left, Right  stations  ·  H words" }
        else if here == "layers" { "L  open the top grate  ·  R pour again  ·  Left, Right  stations  ·  Tab walk  ·  H words" }
        else if here == "bodies" { "Space  throw the roller  ·  R  put it back  ·  Left, Right  stations  ·  Tab walk  ·  H words" }
        else { "Left, Right  stations  ·  Space act  ·  R reset  ·  Tab walk  ·  H words" };
    draw_text(w - 34.0, h - 30.0, keys, 11.0, #{ color: [ink[0], ink[1], ink[2], 0.65], align: "right", layer: 6, shadow: shadow });
}
