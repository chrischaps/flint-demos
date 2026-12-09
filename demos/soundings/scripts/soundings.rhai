// Soundings' director: the tour, every sound a script plays, and every lamp.
//
// The stations are data (demos/soundings/tour.toml). This script flies
// between them, plays them on its own clock when left alone (autoplay), and
// does what the scene's audio_source and audio_trigger components don't: it
// starts and stops the sources on cue, rings the buoys, sounds the horn, runs
// the cutter past, plays the carillon, fades the loops, glides the rotor's
// pitch, moves the desk's faders, calls on the signal lamp, lowers the jar,
// turns the organ's room up and switches the triggers on at their station.
//
// Sound can't be seen, so here every sound is also a light, and every light
// is a reading. A lamp stands at its sound's source and shows the sound where
// it is made: source_rms from sound_level(handle) or audio_level(entity),
// the mixer's own measure of the file at its playhead times its volume,
// before distance, ears and bus, so a lamp is as bright from across the mole
// as from beside it. Everything drawn as a meter, a fader, a column or a
// trace is the mixer's too: audio_level, bus_level, bus_volume, bus_lowpass,
// bus_duck_db, sound_volume, sound_pitch, sound_heard_pitch, sound_position.
// Nothing here works out what the mixer ought to be doing; where a formula
// is drawn (the falloff, the low-pass) it is drawn as a formula.
//
// A station's sounds share a group (its id), so leaving one is
// stop_sound_group(id): no handle has to be remembered for a loop to end.
// Two seconds on, playing_sounds lists the loops still going, and any that
// isn't the new station's is a warning in the log.
//
// Rhai functions see no script-level variables, so every helper is pure or
// acts only through the engine's functions.

// Every sound the scene plays, written out whole. Nothing reads this list:
// it's here so play.chaps.dev's pack finds the files. A scene packed alone
// takes only the sounds it can see named as files, and the play calls below
// and the scene's audio_triggers use bare names ("bell", "knock"), which it
// doesn't follow (Flint#2182). Take this out once that's fixed.
const PACKED_SOUNDS = [
    "audio/bell.wav", "audio/call_1.wav", "audio/call_2.wav", "audio/call_3.wav",
    "audio/clap.wav", "audio/clock.wav", "audio/enter.wav", "audio/exit.wav",
    "audio/horn.wav", "audio/hum.wav", "audio/knock.wav", "audio/motor.wav",
    "audio/music.wav", "audio/ping.wav", "audio/plink.wav", "audio/rain.wav",
    "audio/rotor.wav", "audio/sea.wav", "audio/signal.wav", "audio/thud.wav",
    "audio/whistle.wav", "audio/wind.wav",
];

// ---------------------------------------------------------------------
//  Small maths
// ---------------------------------------------------------------------

fn pi() { 3.14159265 }
fn rad(d) { d * 3.14159265 / 180.0 }
fn deg(r) { r * 180.0 / 3.14159265 }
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
fn hash01(n) { let x = sin(n.to_float() * 12.9898 + 4.1414) * 43758.5453; x - x.floor() }
// Amplitude and decibels: a level under -72 dB is drawn as silence
fn db_of(a) { if a <= 0.00025 { -72.0 } else { 20.0 * ln(a) / ln(10.0) } }
fn amp_of(db) { if db <= -72.0 { 0.0 } else { 10.0 ** (db / 20.0) } }
fn db_text(a) { if a <= 0.001 { "silent" } else { `${fmt1(db_of(a))} dB` } }
// A measured level as a light: -48 dB dark, -8 dB full
fn light_of(a) { clamp01((db_of(a) + 48.0) / 40.0) }
// Move a toward b by at most step
fn toward(a, b, step) { if a < b { min(a + step, b) } else { max(a - step, b) } }

// ---------------------------------------------------------------------
//  Two of the package's formulas, for the plots that draw them
// ---------------------------------------------------------------------

// A placed sound's amplitude at d metres: full inside mn, silent past mx,
// -60 * r^rolloff dB between, r the share of the way from one to the other
fn falloff(d, mn, mx, roll) {
    if d <= mn { return 1.0; }
    if d >= mx { return 0.0; }
    let r = (d - mn) / (mx - mn);
    amp_of(-60.0 * r ** roll)
}

// A two-pole low-pass's gain at f Hz with its cutoff at fc
fn lowpass_gain(f, fc) { 1.0 / sqrt(1.0 + (f / fc) ** 4) }

// A sound as a light where it is made: m is sound_level(handle) or
// audio_level(entity), and source_rms the mixer's measure of the file at its
// playhead times its volume, before distance, ears and bus. 0.31 is a full
// lamp: about a bell's or a ping's loudest sixtieth of a second at volume 1.
fn src(m) { clamp01(m.source_rms * 3.2) }

// ---------------------------------------------------------------------
//  The ring (tools/build_scene.py's place(), slot_deg())
// ---------------------------------------------------------------------

fn slot_deg(tour, k) { 180.0 - num(k) * 360.0 / num(tour.tour.slots) }

// An exhibit-frame point (x along the ring, y over the deck, z toward the
// middle) to world
fn place(tour, k, lx, ly, lz) {
    let th = rad(slot_deg(tour, k));
    let r = num(tour.tour.ring);
    let ox = sin(th);
    let oz = cos(th);
    [r * ox - lx * cos(th) - lz * ox, ly + num(tour.tour.deck), r * oz + lx * sin(th) - lz * oz]
}

// The same, from the plinth's top: an exhibit's children's own coordinates
fn ex_world(tour, k, lx, ly, lz) { place(tour, k, lx, ly + num(tour.tour.top), lz) }

// ---------------------------------------------------------------------
//  A station's camera at u seconds into it: #{ p, a } (position, aim)
// ---------------------------------------------------------------------

fn station_pose(tour, st, u) {
    if st.camera == "orbit" {
        let c = vec3(st.center);
        let ang = rad(num(st.start_deg) + num(st.deg_per_s) * u);
        let r = num(st.radius);
        return #{ p: [c[0] + r * sin(ang), c[1] + num(st.height), c[2] + r * cos(ang)], a: c };
    }
    if st.camera == "point" {
        let p = vec3(st.from);
        let a = vec3(st.at);
        let d = num(st.drift) * sin(u * 0.21);
        return #{ p: [p[0] + d, p[1], p[2]], a: [a[0] - d * 3.0, a[1], a[2]] };
    }
    if st.camera == "glide" {
        let k = 0.5 - 0.5 * cos(2.0 * pi() * u / num(st.period));
        let f = vec3(st.from);
        let g = vec3(st.to);
        let a = vec3(st.at);
        let p = lerp3(f, g, k);
        return #{ p: place(tour, st.slot, p[0], p[1], p[2]), a: place(tour, st.slot, a[0], a[1], a[2]) };
    }
    // exhibit: stand `dist` in toward the middle, swaying round the plinth
    let sw = rad(num(st.sway) * sin(2.0 * pi() * u / num(st.sway_s)));
    let d = num(st.dist);
    #{ p: place(tour, st.slot, -d * sin(sw), num(st.eye), d * cos(sw)),
       a: ex_world(tour, st.slot, 0.0, num(st.look), 0.0) }
}

// Fly from one pose to another: eased, lifted in the middle by how far it goes
fn fly(from, to, k) {
    let e = ease(k);
    let p = lerp3(from.p, to.p, e);
    p[1] += len3(sub3(to.p, from.p)) * 0.10 * sin(pi() * e);
    #{ p: p, a: lerp3(from.a, to.a, e) }
}

// ---------------------------------------------------------------------
//  Lamps, and a few things the stations do
// ---------------------------------------------------------------------

// Light a lamp: a sphere's emissive, and its point light if it has one
fn glow(lamp, k) {
    let e = 0.05 + 4.2 * k;
    let c = lamp.col;
    set_field(lamp.id, "material", "emissive", [c[0] * e, c[1] * e, c[2] * e]);
    if lamp.light > 0.0 { set_field(lamp.id, "light", "intensity", lamp.light * (0.35 + 1.6 * k)); }
}

// Light any drawn thing in a colour
fn shine(id, col, k) { set_field(id, "material", "emissive", [col[0] * k, col[1] * k, col[2] * k]); }

// One row of plain hunt from the last: swap neighbours, from the first
// pair on odd rows and the second on even
fn next_row(row, n) {
    let out = row;
    let i = if n % 2 == 1 { 0 } else { 1 };
    while i + 1 < out.len() {
        let a = out[i];
        out[i] = out[i + 1];
        out[i + 1] = a;
        i += 2;
    }
    out
}

// Hold the frame up for `secs` of real time: a busy loop on the wall clock,
// or a counted one where a script has no wall clock
fn stall(secs) {
    try {
        let began = timestamp();
        let n = 0;
        while began.elapsed < secs { n += 1; }
    } catch {
        let n = 0;
        for i in 0..4000000 { n += i % 7; }
    }
}

fn bench_value(b, i) { let v = b.values[i]; if type_of(v) == "string" || type_of(v) == "bool" { v } else { num(v) } }
fn bench_text(b, i) { let v = b.values[i]; if type_of(v) == "string" { `"${v}"` } else if type_of(v) == "bool" { `${v}` } else { `${num(v)}` } }

// ---------------------------------------------------------------------
//  State
// ---------------------------------------------------------------------

let tour = #{};
let stations = [];
let idx = 0;
let st_start = 0.0;
let first = true;
let from_pose = ();
let last_pose = #{ p: [0.0, 8.0, 30.0], a: [0.0, 3.0, 0.0] };
let auto_play = true;
let auto_t = 0.0;
let captions = true;
let walking = false;
let walker = -1;              // the first-person player, walked on a walk (Tab)
let prompt = "";              // what F would do here, when there is something in reach
let readout = "";
let debug_cam = ();
let cam_p = [0.0, 8.0, 30.0];
let cam_f = [0.0, 0.0, -1.0];
let was = "";                 // whose sounds are playing: a station's id (or "walk") is its sounds' group
let audit_at = -1.0;          // when to list the loops still playing
let hist_due = 0.0;           // the traces take a point 30 times a second

// the lamps, and what the mixer said this frame
let lamps = #{};              // name -> #{ id, col, light }
let lit = #{};                // name -> this frame's level
let bus_names = [];
let bus_parent = #{};
let bus_set = #{};            // what the director last asked of each bus (set_bus_volume)
let bus_vol = #{};            // bus_volume(bus): where the mixer has it, part way along a fade
let bus_user = #{};           // the player's own (user_bus_volume)
let bus_cut_set = #{};        // the low-pass asked for, Hz
let bus_cut = #{};            // bus_lowpass(bus): where the mixer has it
let bus_lv = #{};             // bus_level(bus).rms
let duck_db = 0.0;            // bus_duck_db("music")
let master_set = 20000.0;
let meter = [0.0, 0.0];       // audio_level()'s two sides, with a meter's fall
let ears_lr = [0.0, 0.0];     // bus_level("world")'s two sides
let heard_n = 0;              // sounds_playing()
let srcs = #{};               // audio_source entities: name -> #{ id, vol, goal, on, name }

// the harbour
let buoys = [];               // #{ id, x, z, pitch, h }: h its last bell's handle
let ring_next = 1.0;
let ring_n = 0;
let horn_next = 4.0;
let horn = -1;                // the lighthouse's horn: an audio_source, sent to the shore
let tender_a = 2.4;
let tender_w = 0.12;
let tender_pitch = 1.0;
let pipes = [];
let cutter = ();              // the pass under way: #{ h, t0, dir, doppler }
let cutter_n = 0;
let cutter_next = 0.0;
let cutter_d = 0.0;           // metres from the listener, last frame
let cutter_v = 0.0;           // how fast that is closing, m/s
let cutter_heard = 1.0;       // sound_heard_pitch: the rate the mixer plays its whistle at
let pass_hist = [];           // [t, that rate, doppler]

// the exhibits
let beacon_culled = false;
let ping_n = 0;
let ping_next = 0.0;
let pingers = [];
let row = [1, 2, 3, 4, 5, 6, 7, 8];
let row_n = 0;
let row_at = 0;
let bell_next = 0.0;
let bell_h = [];              // each bell's last stroke: its handle
let bell_ids = [];
let bell_pitch = [];
let rows_shown = [];
let last_call = "";
let by_hand = -100.0;
let rain = ();                // #{ h, vol, to }: a loop's handle, its volume as the mixer has it, where it is going
let wind = ();
let loop_hist = [];           // [t, rain, wind]
let calls = [];               // the queue: sound names waiting
let speaking = ();            // the call sounding: #{ h, name, t0 }
let call_lit = -1;
let queue_round = -1;
let rotor = ();               // the rotor's loop: its handle
let rotor_pitch = 0.5;
let rotor_goal = 0.5;
let rotor_step = -1;
let rotor_angle = 0.0;
let pitch_hist = [];          // [t, pitch]
let desk_key = 0;
let desk_touched = false;
let desk_step = -1;
let desk_next = [0.0, 0.0, 0.0];
let duck_hist = [];           // [t, db, keyed]
let duck_round = -1;
let signal_h = 0;             // the signal lamp's call: its handle
let jar_down = false;
let jar = 0.0;                // 0 up, 1 down: where bus_lowpass("bells") is between 20 kHz and 500 Hz
let jar_touched = false;
let strike_next = 0.0;
let strike_h = 0;
let room_wet = 0.0;           // the reverb asked of the music bus
let room_step = -1;
let room_hist = [];           // [t, music's level, shore's level]
let room_marks = [];          // [t, what happened]
let organ_cut = false;
let plate_hits = #{ wood: 0, glass: 0, drum: 0 };
let last_impulse = 0.0;
let gate_in = 0;
let gate_out = 0;
let handbell_n = 0;
let ball_round = [-1, -1, -1];
let trig_ids = [];            // the three plates and the gate: their audio_triggers start switched off
let trig_live = false;        // they are switched on: at their station, or a walker is near
let trig_start = 0.0;
let bob_round = -1;
let clock_sum = -1.0;
let clock_pos = 0.0;
let clock_stalls = 0;
let clock_stalled = false;
let clock_stepped = false;    // the run steps game time: a stalled frame is as long as any other
let bench_at = [];
let bench_key = 0;
let bench_step = -1;
let bench_touched = false;
let bench_play = false;
let bench = ();               // the bench's sound: #{ h, name, looped }
let bench_note = "";
let bench_result = "";
let bench_peak = 0.0;
let bench_pos = [0.0, 0.0, 0.0];

fn on_init() {
    tour = load_data("demos/soundings/tour.toml");
    stations = tour.station;
    // The ears go where the frame is drawn from, for the whole scene: the
    // tour's camera at a station, the walker's eye on a walk (Flint#2098).
    // Unsaid, a scene with a first-person player is heard from that player.
    set_listener_to_camera(true);
    // The walker waits where the scene put it, with no speed, no jump and no
    // mouse, and nobody is "the player" until a walk begins (Tab)
    walker = get_entity("walker");
    set_mouse_look(false);
    set_cursor_captured(false);
    set_player(());
    horn = get_entity("lighthouse_horn");
    for n in ["trig_plate_wood", "trig_plate_glass", "trig_plate_drum", "trig_gate"] { trig_ids.push(get_entity(n)); }
    // The mixer's own tree (audio_buses, Flint#2078): the engine's sfx and
    // music, and the buses this scene declares. It lists each bus after its
    // parent; the desk wants each straight under it, so walk it depth-first.
    let all = audio_buses();
    let stack = [];
    for i in 0..all.len() { let b = all[all.len() - 1 - i]; if b.parent == "master" { stack.push(b); } }
    while stack.len() > 0 {
        let b = stack.pop();
        for i in 0..all.len() { let c = all[all.len() - 1 - i]; if c.parent == b.name { stack.push(c); } }
        bus_names.push(b.name);
        bus_parent[b.name] = b.parent;
        bus_set[b.name] = 1.0;
        bus_vol[b.name] = 1.0;
        bus_user[b.name] = 1.0;
        bus_cut_set[b.name] = 20000.0;
        bus_cut[b.name] = 20000.0;
        bus_lv[b.name] = 0.0;
    }
    let cols = #{ sfx: [0.92, 0.94, 1.0], music: [0.80, 0.42, 1.0], world: [1.0, 0.60, 0.20],
                  weather: [0.32, 0.62, 1.0], bells: [1.0, 0.84, 0.50], shore: [0.35, 0.85, 0.90],
                  signal: [0.30, 1.0, 0.55] };
    // every lamp: its entity, its bus's colour, its point light's strength (0: none)
    let list = [["organ_lamp", "music", 3.0], ["lighthouse_lamp", "world", 0.0], ["tender_lamp", "world", 2.0],
                ["cutter_lamp", "world", 2.6],
                ["source_lamp", "world", 2.5], ["rolloff_lamp_0", "world", 0.0], ["rolloff_lamp_1", "world", 1.6],
                ["rolloff_lamp_2", "world", 0.0], ["carillon_lamp", "bells", 2.2], ["loops_lamp", "weather", 1.8],
                ["loops_call_0", "signal", 0.0], ["loops_call_1", "signal", 0.0], ["loops_call_2", "signal", 0.0],
                ["pitch_tip", "world", 0.0], ["pitch_lamp", "world", 2.0], ["duck_lamp", "signal", 0.6],
                ["lowpass_lamp", "bells", 2.2], ["triggers_lamp", "sfx", 2.4], ["clock_lamp", "sfx", 1.6],
                ["bench_lamp", "bells", 0.0]];
    for b in bus_names { list.push([`buses_lamp_${b}`, b, 0.0]); }
    for k in 0..7 { list.push([`buoy_${k}_lamp`, "bells", 0.0]); }
    for l in list { lamps[l[0]] = #{ id: get_entity(l[0]), col: cols[l[1]], light: l[2] }; }
    // the buoys' notes: A minor pentatonic over the one bell
    let notes = [1.0, 1.189, 1.335, 1.498, 1.782, 2.0, 0.891];
    for k in 0..7 {
        let id = get_entity(`buoy_${k}`);
        let p = get_position(id);
        buoys.push(#{ id: id, x: p.x, z: p.z, pitch: notes[k], h: 0 });
    }
    for i in 0..12 { pipes.push(get_entity(`organ_pipe_${pad2(i)}`)); }
    for i in 0..3 { pingers.push(get_entity(`rolloff_pinger_${i}`)); }
    for i in 0..8 {
        bell_ids.push(get_entity(`carillon_bell_${i}`));
        bell_pitch.push(2.0 ** ([0, 2, 4, 5, 7, 9, 11, 12][i].to_float() / 12.0));
        bell_h.push(0);
    }
    // The audio_source entities. The sea plays from the start (autoplay); the
    // rest wait for play_audio, and the director sets how loud each is.
    srcs.sea = #{ id: get_entity("sea_bed"), vol: 0.0, goal: 0.0, on: true, name: "sea" };
    srcs.organ = #{ id: get_entity("organ"), vol: 0.0, goal: 0.0, on: false, name: "music" };
    srcs.tender = #{ id: get_entity("tender"), vol: 0.0, goal: 0.0, on: false, name: "motor" };
    srcs.beacon = #{ id: get_entity("source_beacon"), vol: 0.0, goal: 0.0, on: false, name: "hum" };
    srcs.clock = #{ id: get_entity("clock_source"), vol: 0.0, goal: 0.0, on: false, name: "clock" };
    for b in tour.bench { bench_at.push(b.at.to_int()); }
    shine(get_entity("buses_key"), [0.9, 0.85, 0.75], 2.2);
    // The mole is 35 m across and the fog hides the rest: shadows over 60 m, not 200
    set_quality(#{ shadow_distance: 60.0, shadow_cascades: 4, shadow_resolution: 4096 });
}

fn on_event(name, data) {
    // the plates', the gate's and the hand bell's own scripts count what their triggers answer
    if name == "plate" { plate_hits[data.plate] += 1; last_impulse = data.impulse; }
    if name == "gate" { if data.entered { gate_in += 1; } else { gate_out += 1; } }
    if name == "handbell" { handbell_n += 1; }
    if name == "debug_cam" { debug_cam = data.cam; }
}

fn on_update() {
    let t = total_time();
    let dt = delta_time();
    let hold = num(tour.tour.hold);
    let flight = num(tour.tour.flight);
    let pl = tour.place;
    let rm = tour.room;
    let want = -1;

    // --- Outside: a timeline picks a station, captions off for stills ---
    let e = expression();
    if e.contains("captions") { captions = e.captions; }
    if e.contains("station") && (e.station.to_int() - 1 != idx || first) {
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
    let walk_changed = false;
    if is_action_just_pressed("walk") {
        walking = !walking;
        auto_play = false;
        walk_changed = true;
        // On a walk the first-person player has its legs and the mouse, and F
        // reaches from it; on the tour it stands where it was left
        let wk = tour.walk;
        set_mouse_look(walking);
        set_cursor_captured(walking);
        if walking { set_player(walker); } else { set_player(()); }
        set_field(walker, "character_controller", "move_speed", if walking { num(wk.speed) } else { 0.0 });
        set_field(walker, "character_controller", "jump_force", if walking { num(wk.jump) } else { 0.0 });
        set_field(walker, "character_controller", "look_sensitivity", if walking { num(wk.look) } else { 0.0 });
        if !walking {
            let p = get_camera_position();
            let d = get_camera_direction();
            last_pose = #{ p: [p.x, p.y, p.z], a: [p.x + d.x * 5.0, p.y + d.y * 5.0, p.z + d.z * 5.0] };
            want = idx;
        }
    }
    let act = !walking && is_action_just_pressed("act");
    let reset = is_action_just_pressed("reset");

    // --- Autoplay's clock ---
    if auto_play {
        auto_t += dt;
        let a = (auto_t / hold).floor().to_int() % stations.len();
        if a != idx { want = a; }
    }

    // --- Going to a station: fly from wherever the camera is ---
    let entered = first || walk_changed;
    if want != -1 {
        let n = stations.len();
        idx = ((want % n) + n) % n;
        st_start = t;
        from_pose = if cut { () } else { last_pose };
        entered = true;
    }
    first = false;
    let st = stations[idx];
    let u = t - st_start;
    let here = if walking { "walk" } else { st.id };

    // --- The camera, which is the listener ---
    if !walking {
        let pose = station_pose(tour, st, u);
        if from_pose != () && u < flight { pose = fly(from_pose, pose, u / flight); }
        if debug_cam != () { pose = #{ p: [debug_cam[0], debug_cam[1], debug_cam[2]], a: [debug_cam[3], debug_cam[4], debug_cam[5]] }; }
        set_camera_position(pose.p[0], pose.p[1], pose.p[2]);
        set_camera_target(pose.a[0], pose.a[1], pose.a[2]);
        last_pose = pose;
        cam_p = pose.p;
        cam_f = sub3(pose.a, pose.p);
    } else {
        // The walk is the first-person package's: its eye is the camera, and
        // the camera is the listener, as on the tour
        let p = get_camera_position();
        let d = get_camera_direction();
        cam_p = [p.x, p.y, p.z];
        cam_f = [d.x, d.y, d.z];
        // what F would do from here: the nearest interactable in reach, if any
        let near = find_nearest_interactable();
        prompt = if near != () { `F  ${near.prompt_text}` } else { "" };
    }

    // --- Leaving a station: let go of what it was playing ---
    if entered {
        // Everything a station plays is in its group, so this is the whole of
        // it: the loops, and whatever one-shot is still ringing. Then the
        // mixer is put back as it was found, each bus over a fade of its own.
        if was != "" { stop_sound_group(was, 0.8); }
        was = here;
        audit_at = t + 2.0;
        for b in bus_names {
            if bus_set[b] != 1.0 { bus_set[b] = 1.0; set_bus_volume(b, 1.0, 0.5); }
            if bus_cut_set[b] != 20000.0 { bus_cut_set[b] = 20000.0; set_bus_lowpass(b, 20000.0, 0.4); }
        }
        if master_set != 20000.0 { master_set = 20000.0; set_audio_lowpass(20000.0, 0.3); }
        if room_wet != 0.0 { room_wet = 0.0; set_bus_reverb("music", 0.0, 0.8); }
        // the horn is the scene's, in no station's group: it goes with whichever station sounded it
        stop_audio(horn, 0.8);
        organ_cut = false;
        rain = ();
        wind = ();
        rotor = ();
        bench = ();
        calls = [];
        jar_down = false;
        jar_touched = false;
        desk_touched = false;
        desk_step = -1;
        bench_touched = false;
        bench_step = -1;
        clock_sum = -1.0;
        clock_stalled = false;
        if cutter != () { cutter = (); set_position(get_entity("cutter"), num(pl.cutter_x), -30.0, 0.0); }
        lit = #{};
    }
    // The audit: two seconds on (the fade is 0.8 s), the only loops playing
    // are this station's. playing_sounds is the engine's own account of what
    // scripts started, so a loop nobody holds a handle to still shows here.
    if audit_at > 0.0 && t >= audit_at {
        audit_at = -1.0;
        for p in playing_sounds(#{ looping: true }) {
            if p.group != here {
                log_warn(`soundings: the "${p.name}" loop (group ${p.group}, handle ${p.handle}) is still playing 2 s after its station was left`);
            }
        }
    }
    for n in lamps.keys() { lit[n] = 0.0; }

    // =================================================================
    //  What the mixer says, read once a frame: every meter below is one
    //  of these, as the frame began
    // =================================================================
    for b in bus_names {
        let v = bus_volume(b);
        if v >= 0.0 { bus_vol[b] = v; }
        let hz = bus_lowpass(b);
        if hz > 0.0 { bus_cut[b] = hz; }
        bus_user[b] = user_bus_volume(b);
        bus_lv[b] = bus_level(b).rms;
    }
    duck_db = bus_duck_db("music");
    heard_n = sounds_playing();
    let mix = audio_level();
    let fall = 1.0 - min(dt * 5.0, 1.0);
    meter[0] = max(mix.rms_left, meter[0] * fall);
    meter[1] = max(mix.rms_right, meter[1] * fall);
    let sample = t >= hist_due;
    if sample { hist_due = t + 0.0332; }

    // =================================================================
    //  The scene's own sources: started and stopped on cue, and the
    //  director sets how loud
    // =================================================================
    let on_sea = here == "soundings" || here == "rolloff" || here == "walk";
    srcs.sea.goal = if on_sea { 0.5 } else if here == "ears" { 0.25 }
        else if here == "source" || here == "pitch" || here == "bench" || here == "passing" { 0.22 } else { 0.1 };
    srcs.organ.goal = if here == "soundings" { 0.3 } else if here == "walk" { 0.5 } else if here == "buses" { 0.8 }
        else if here == "duck" { 0.9 } else if here == "lowpass" { 0.55 } else if here == "room" { 0.85 } else { 0.0 };
    srcs.tender.goal = if here == "ears" { 0.9 } else if here == "pitch" { 0.8 } else if here == "soundings" || here == "walk" { 0.55 } else { 0.0 };
    srcs.beacon.goal = if here == "source" { 1.0 } else if here == "walk" { 0.7 } else { 0.0 };
    // the click track falls away within 16 m (its own rolloff), so a walker hears it near its exhibit only
    srcs.clock.goal = if here == "clock" { 0.9 } else if here == "walk" { 0.5 } else { 0.0 };
    for n in srcs.keys() {
        let s = srcs[n];
        // play_audio starts a source from its beginning; stop_audio holds it until the next
        if s.goal > 0.0 && !s.on && !(n == "organ" && organ_cut) { play_audio(s.id); s.on = true; }
        if s.vol != s.goal {
            s.vol = toward(s.vol, s.goal, dt * 1.6);
            set_field(s.id, "audio_source", "volume", s.vol);
        }
        if s.on && s.goal == 0.0 && s.vol == 0.0 && n != "sea" { stop_audio(s.id); s.on = false; }
        srcs[n] = s;
    }

    // =================================================================
    //  The harbour: buoys on the swell, the horn, the tender, the cutter
    // =================================================================
    for k in 0..buoys.len() {
        let b = buoys[k];
        let n = ocean_normal(b.x, b.z);
        set_position(b.id, b.x, ocean_height(b.x, b.z) - 0.05, b.z);
        set_rotation(b.id, deg(atan2(n.z, n.y)) * 0.8, 0.0, -deg(atan2(n.x, n.y)) * 0.8);
    }
    let harbour = here == "soundings" || here == "walk";
    if entered && harbour { ring_next = t + 0.8; horn_next = t + 5.0; }
    if harbour && t >= ring_next {
        // which buoy the swell rocks next: the same every run. The bell is
        // played on the buoy, so it rides the swell with it; max_same is room
        // for every bell that can be ringing at once (the cap is 4 unsaid).
        let k = (hash01(ring_n * 7 + 3) * 7.0).floor().to_int() % 7;
        let vol = 0.45 + 0.45 * hash01(ring_n * 13 + 5);
        let b = buoys[k];
        b.h = play_sound_on(b.id, "bell", #{ volume: vol, pitch: b.pitch, bus: "bells", min_distance: num(pl.buoy_min),
            max_distance: num(pl.buoy_max), rolloff: num(pl.buoy_rolloff), max_same: 7, group: here });
        buoys[k] = b;
        ring_n += 1;
        ring_next = t + 0.45 + 1.1 * hash01(ring_n * 3 + 1);
    }
    // each buoy's lamp is its last bell, where it rings: a far buoy's as bright as a near one's
    for k in 0..buoys.len() { lit[`buoy_${k}_lamp`] = 1.2 * src(sound_level(buoys[k].h)); }
    if harbour && t >= horn_next {
        // the horn is an audio_source 220 m off, on the world bus with a send
        // to the shore (audio_source.send): play_audio sounds it once
        play_audio(horn);
        horn_next = t + num(pl.horn_every);
    }
    lit.lighthouse_lamp = src(audio_level(horn));

    // The tender: round the mole, clockwise seen from above. At the ears
    // station it starts off to the left and crosses in front 6 s in.
    if entered && here == "ears" { tender_a = 0.21 * (6.0 + flight); }
    let throttle = if here == "ears" { 0.21 } else if here == "pitch" { 0.10 + 0.09 * (0.5 + 0.5 * sin(u * 0.9)) } else { 0.12 };
    tender_w = toward(tender_w, throttle, dt * 0.08);
    tender_a -= tender_w * dt;
    let tr = num(pl.tender_ring);
    let tx = tr * sin(tender_a);
    let tz = tr * cos(tender_a);
    set_position(srcs.tender.id, tx, ocean_height(tx, tz) - 0.1, tz);
    set_rotation(srcs.tender.id, 0.0, deg(atan2(-cos(tender_a), sin(tender_a))), 0.0);
    // the engine's note follows its speed: an audio_source's pitch is read live
    let tp = 0.7 + 2.2 * tender_w;
    if abs(tp - tender_pitch) > 0.004 { tender_pitch = tp; set_field(srcs.tender.id, "audio_source", "pitch", tp); }

    // The cutter: a straight run past the west side, 168 m at 24 m/s, its
    // whistle a loop played on it. At its station it goes by twice, without
    // Doppler and then with; on a walk it comes by now and then, with.
    let cutter_id = get_entity("cutter");
    let cx = num(pl.cutter_x);
    let run = num(pl.cutter_run);
    let speed = num(pl.cutter_speed);
    if entered && (here == "passing" || here == "walk") {
        cutter_n = 0;
        cutter_next = t + if here == "passing" { 1.0 } else { 9.0 };
        pass_hist = [];
    }
    if cutter == () && (here == "passing" || here == "walk") && t >= cutter_next && (here == "walk" || cutter_n < 2) {
        let dop = if here == "passing" && cutter_n == 0 { 0.0 } else { 1.0 };
        let dir = if cutter_n % 2 == 0 { 1.0 } else { -1.0 };
        set_position(cutter_id, cx, 0.0, run * dir);
        let h = play_sound_on(cutter_id, "whistle", #{ looping: true, volume: 0.85, bus: "world", doppler: dop,
            min_distance: num(pl.cutter_min), max_distance: num(pl.cutter_max), rolloff: num(pl.cutter_rolloff), group: here });
        cutter = #{ h: h, t0: t, dir: dir, doppler: dop };
        cutter_d = -1.0;
        cutter_v = 0.0;
        cutter_heard = 1.0;
        cutter_n += 1;
    }
    if cutter != () {
        let z = cutter.dir * (run - speed * (t - cutter.t0));
        if abs(z) > run {
            // the run is over: the whistle fades out, and the cutter waits under the sea
            stop_sound(cutter.h, 0.25);
            cutter = ();
            cutter_v = 0.0;
            set_position(cutter_id, cx, -30.0, 0.0);
            cutter_next = t + if here == "passing" { 0.5 } else { 22.0 };
        } else {
            set_position(cutter_id, cx, ocean_height(cx, z) + 0.05, z);
            set_rotation(cutter_id, 0.0, if cutter.dir > 0.0 { 180.0 } else { 0.0 }, 0.0);
            let d = len3(sub3([cx, 2.5, z], cam_p));
            if cutter_d >= 0.0 && dt > 0.0 { cutter_v = (cutter_d - d) / dt; }
            cutter_d = d;
            lit.cutter_lamp = 1.3 * src(sound_level(cutter.h));
            // the rate the mixer plays the whistle at: its pitch (1) times the Doppler shift
            let hp = sound_heard_pitch(cutter.h);
            if hp > 0.0 { cutter_heard = hp; }
            if sample && here == "passing" && hp > 0.0 {
                pass_hist.push([t, hp, cutter.doppler]);
                if pass_hist.len() > 450 { pass_hist.remove(0); }
            }
        }
    }

    // =================================================================
    //  Each source's place in its file, and its light
    // =================================================================
    // audio_position is the mixer's own clock for an audio_source: -1 while it is stopped
    let music_at = audio_position(srcs.organ.id);
    let music_now = src(audio_level(srcs.organ.id));
    // The organ's lantern is its bus as the mixer measured it: it dims when
    // the music is ducked, and glows on with the room after the pipes stop
    lit.organ_lamp = light_of(bus_lv.music) * 1.1;
    // the pipes: the arpeggio's note picks one, the pad lights them all a little
    let note = (max(music_at, 0.0) / 0.25).floor().to_int();
    let since = music_at - note.to_float() * 0.25;
    let hot = (([0, 1, 2, 3, 2, 1, 3, 2][note % 8]) * 3 + (note / 8) * 2) % 12;
    for i in 0..12 {
        let k = if music_at < 0.0 { 0.0 } else { 0.17 * music_now + srcs.organ.vol * (if i == hot { 1.1 * exp(-since * 5.0) } else if (i + 6) % 12 == hot { 0.35 * exp(-since * 5.0) } else { 0.0 }) };
        shine(pipes[i], [0.80, 0.42, 1.0], 2.6 * k);
    }
    // a source's light is audio_level(entity): the engine's note at the tender, the hum at the beacon
    lit.tender_lamp = 1.8 * src(audio_level(srcs.tender.id));
    lit.source_lamp = 1.2 * src(audio_level(srcs.beacon.id));

    // =================================================================
    //  2  A sound has a place
    // =================================================================
    let beacon_p = ex_world(tour, 0, 0.0, 2.22, 0.0);
    let beacon_d = len3(sub3(beacon_p, cam_p));
    // Flint pauses a placed loop 10% past max_distance and resumes it inside 5%
    if beacon_d > num(pl.beacon_max) * 1.1 { beacon_culled = true; }
    if beacon_d < num(pl.beacon_max) * 1.05 { beacon_culled = false; }

    // =================================================================
    //  3  Rolloff: three pingers in turn, each an audio_source with its
    //     own rolloff; play_audio starts a one-shot source again
    // =================================================================
    if here == "rolloff" {
        if entered { ping_next = t + 0.6; ping_n = 0; }
        if t >= ping_next {
            let i = ping_n % 3;
            play_audio(pingers[i]);
            ping_n += 1;
            ping_next = t + if i == 2 { 0.9 } else { 0.42 };
        }
    }
    for i in 0..3 { lit[`rolloff_lamp_${i}`] = src(audio_level(pingers[i])); }

    // =================================================================
    //  6  The carillon: plain hunt on eight, one file at eight pitches,
    //     each bell heard from where it hangs
    // =================================================================
    if here == "carillon" {
        if entered || reset { row = [1, 2, 3, 4, 5, 6, 7, 8]; row_n = 0; row_at = 0; rows_shown = []; bell_next = t + flight * 0.7; by_hand = -100.0; }
        let hand = act;
        if hand { by_hand = t; }
        // left alone for 2.5 s after a hand stroke, the script rings on
        if hand || (t >= bell_next && t - by_hand > 2.5) {
            let b = row[row_at];              // 1 is the treble, the highest
            let i = 8 - b;
            // The lowest bell rings for 2.6 s and a stroke comes every 0.2 s:
            // up to twelve of one sound at once, which max_same makes room for
            // (unsaid, the cap is four, and the fifth stroke cuts the first bell)
            let p = ex_world(tour, 2, -2.28 + i.to_float() * 0.65, 1.9, -0.2);
            let h = play_sound_at("bell", p[0], p[1], p[2], #{ volume: 0.5, pitch: bell_pitch[i], bus: "bells",
                min_distance: 5.0, max_distance: 60.0, max_same: 12, group: here });
            bell_h[i] = h;
            last_call = `play_sound_at("bell", ${fmt1(p[0])}, ${fmt1(p[1])}, ${fmt1(p[2])}, #{ pitch: ${fmt3(bell_pitch[i])}, max_same: 12, bus: "bells" })  ->  ${h}`;
            row_at += 1;
            let gap = 0.2;
            if row_at >= 8 {
                rows_shown.push(row);
                if rows_shown.len() > 7 { rows_shown.remove(0); }
                row_n += 1;
                row = next_row(row, row_n);
                row_at = 0;
                // the pause at each handstroke lead, as ringers leave it
                if row_n % 2 == 0 { gap = 0.4; }
            }
            bell_next = t + gap;
        }
    }
    let bell_sum = 0.0;
    for i in 0..8 {
        // a bell's light is its last stroke where it hangs (struck at volume 0.5, so twice the reading)
        let k = clamp01(2.0 * src(sound_level(bell_h[i])));
        // squared: a bell's light falls off faster than its sound, so the stroke shows
        shine(bell_ids[i], [1.0, 0.84, 0.50], 0.06 + 2.6 * k * k);
        bell_sum = max(bell_sum, k);
    }
    lit.carillon_lamp = 0.25 + 0.5 * bell_sum;

    // =================================================================
    //  7  Loops, fades and a queue
    // =================================================================
    if here == "loops" {
        if entered {
            // started silent, then faded up: a loop plays until something stops it
            rain = #{ h: play_sound("rain", #{ volume: 0.0, looping: true, bus: "weather", group: here }), vol: 0.0, to: 0.0 };
            wind = #{ h: play_sound("wind", #{ volume: 0.0, looping: true, bus: "weather", group: here }), vol: 0.0, to: 0.0 };
            loop_hist = [];
            queue_round = -1;
            speaking = ();
            call_lit = -1;
        }
        // every 5 s the two change places, over 2.5 s: one call each, and the mixer runs the fade
        let phase = ((u - flight * 0.6) / 5.0).floor().to_int();
        let want_rain = if phase < 0 { 0.0 } else if phase % 2 == 0 { 0.75 } else { 0.08 };
        let want_wind = if phase < 0 { 0.0 } else if phase % 2 == 0 { 0.08 } else { 0.75 };
        if rain.to != want_rain { rain.to = want_rain; set_sound_volume(rain.h, want_rain, 2.5); }
        if wind.to != want_wind { wind.to = want_wind; set_sound_volume(wind.h, want_wind, 2.5); }
        // the queue: three calls every 8 s, each waiting for the last to end
        let round = ((u - 3.0) / 8.0).floor().to_int();
        if u > 3.0 && (round != queue_round || act) {
            queue_round = round;
            calls = ["call_1", "call_2", "call_3"];
        }
        // is_sound_playing is true from the frame after play_sound
        let busy = speaking != () && (t - speaking.t0 < 0.1 || is_sound_playing(speaking.h));
        if calls.len() > 0 && !busy {
            let name = calls.remove(0);
            speaking = #{ h: play_sound(name, #{ volume: 0.5, bus: "signal", group: here }), name: name, t0: t };
            call_lit = 2 - calls.len();
            busy = true;
        }
        if !busy { call_lit = -1; }
    }
    if rain != () {
        // each loop's volume where the mixer has it, part way along its fade
        let rv = sound_volume(rain.h);
        if rv >= 0.0 { rain.vol = rv; }
        let wv = sound_volume(wind.h);
        if wv >= 0.0 { wind.vol = wv; }
        if sample { loop_hist.push([t, rain.vol, wind.vol]); if loop_hist.len() > 300 { loop_hist.remove(0); } }
        set_scale(get_entity("loops_core_rain"), 1.0, max(rain.vol / 0.75, 0.02), 1.0);
        set_scale(get_entity("loops_core_wind"), 1.0, max(wind.vol / 0.75, 0.02), 1.0);
        // and each one's level where it is made: noise is quiet by a bell's measure, so twice the reading
        shine(get_entity("loops_fill_rain"), [0.32, 0.62, 1.0], 0.3 + 2.2 * clamp01(2.0 * src(sound_level(rain.h))));
        shine(get_entity("loops_fill_wind"), [0.62, 0.80, 0.90], 0.3 + 2.2 * clamp01(2.0 * src(sound_level(wind.h))));
        lit.loops_lamp = 0.3;
    } else {
        set_scale(get_entity("loops_core_rain"), 1.0, 0.02, 1.0);
        set_scale(get_entity("loops_core_wind"), 1.0, 0.02, 1.0);
    }
    if speaking != () && here == "loops" && call_lit >= 0 {
        lit[`loops_call_${call_lit}`] = 1.4 * src(sound_level(speaking.h));
    }

    // =================================================================
    //  8  Pitch: the rotor's note, glided
    // =================================================================
    if here == "pitch" {
        if entered {
            let p = ex_world(tour, 4, 0.0, 1.75, 0.0);
            rotor = play_sound_at("rotor", p[0], p[1], p[2], #{ volume: 0.5, pitch: 0.5, looping: true, bus: "world",
                min_distance: 4.0, max_distance: 40.0, group: here });
            rotor_pitch = 0.5;
            rotor_goal = 0.5;
            rotor_step = -1;
            pitch_hist = [];
        }
        let step = ((u - flight * 0.5) / 2.8).floor().to_int();
        if act { rotor_step = -2; }
        if (step != rotor_step && step >= 0) || act {
            if !act { rotor_step = step; }
            let goals = [1.0, 2.0, 1.5, 0.75, 0.5];
            let k = 0;
            for i in 0..goals.len() { if goals[i] == rotor_goal { k = (i + 1) % goals.len(); } }
            if step == 0 && !act { k = 0; }
            rotor_goal = goals[k];
            set_sound_pitch(rotor, rotor_goal, 1.2);
        }
        // the pitch where the mixer has it, part way along its glide
        let rp = sound_pitch(rotor);
        if rp > 0.0 { rotor_pitch = rp; }
        if sample { pitch_hist.push([t, rotor_pitch]); if pitch_hist.len() > 280 { pitch_hist.remove(0); } }
    }
    if rotor != () {
        rotor_angle += 300.0 * rotor_pitch * dt;
        lit.pitch_tip = clamp01(2.0 * src(sound_level(rotor))) * 0.6 + 0.3;
        lit.pitch_lamp = 0.3;
    }
    set_rotation(get_entity("pitch_rotor"), 0.0, 0.0, rotor_angle % 360.0);

    // =================================================================
    //  9  The desk
    // =================================================================
    if here == "buses" {
        if entered {
            play_sound("rain", #{ volume: 0.45, looping: true, bus: "weather", group: here });
            desk_next = [t + 1.0, t + 1.6, t + 13.0];
        }
        let nb = bus_names.len();
        let b = bus_names[desk_key];
        let ask = -1.0;
        if is_action_just_pressed("bench_up") { desk_key = (desk_key + nb - 1) % nb; desk_touched = true; }
        if is_action_just_pressed("bench_down") { desk_key = (desk_key + 1) % nb; desk_touched = true; }
        if is_action_just_pressed("bench_more") { ask = min(bus_set[b] + 0.1, 1.0); }
        if is_action_just_pressed("bench_less") { ask = max(bus_set[b] - 0.1, 0.0); }
        if ask >= 0.0 { bus_set[b] = ask; set_bus_volume(b, ask, 0.15); desk_touched = true; }
        if reset { for k in bus_names { bus_set[k] = 1.0; set_bus_volume(k, 1.0, 0.3); } desk_touched = true; }
        // your own volume: kept by the player between runs, so only a key changes it
        if is_action_just_pressed("user") {
            let v = user_bus_volume("music");
            set_user_bus_volume("music", if v > 0.8 { 0.6 } else if v > 0.45 { 0.3 } else { 1.0 });
        }
        // until you touch it: the weather alone, then the world, then the music.
        // One call a move: the mixer fades the bus, evenly in decibels.
        if !desk_touched {
            let steps = [[3.2, "weather", 0.0], [5.6, "weather", 1.0], [7.2, "world", 0.12], [10.0, "world", 1.0], [11.2, "music", 0.25], [14.2, "music", 1.0]];
            while desk_step + 1 < steps.len() && u >= steps[desk_step + 1][0] {
                desk_step += 1;
                let k = steps[desk_step][1];
                bus_set[k] = steps[desk_step][2];
                set_bus_volume(k, bus_set[k], 0.6);
                for i in 0..nb { if bus_names[i] == k { desk_key = i; } }
            }
        }
        // something on every bus: a bell, a plink with its echo off the shore, and once a call
        if t >= desk_next[0] { play_sound("bell", #{ volume: 0.4, pitch: [1.0, 1.335, 1.498, 2.0][(t.floor().to_int()) % 4], bus: "bells", group: here }); desk_next[0] = t + 1.3; }
        if t >= desk_next[1] { play_sound("plink", #{ volume: 0.4, bus: "sfx", send: "shore", send_volume: 0.7, group: here }); desk_next[1] = t + 2.1; }
        if t >= desk_next[2] { play_sound("call_2", #{ volume: 0.5, bus: "signal", group: here }); desk_next[2] = t + 100.0; }
    }
    for i in 0..bus_names.len() {
        // a fader stands at bus_volume(bus), and its lamp is bus_level(bus)
        let b = bus_names[i];
        set_position(get_entity(`buses_fader_${b}`), -2.1 + 0.7 * i.to_float(), 0.3 + 1.3 * clamp01(bus_vol[b]), -0.33);
        lit[`buses_lamp_${b}`] = light_of(bus_lv[b]);
    }

    // =================================================================
    //  10  The duck: the signal lamp's call, and the music's dip
    // =================================================================
    if here == "duck" {
        if entered { duck_round = -1; duck_hist = []; }
        let round = ((u - 3.0) / 6.5).floor().to_int();
        if (u > 3.0 && round != duck_round) || act {
            if !act { duck_round = round; }
            signal_h = play_sound("signal", #{ volume: 0.6, bus: "signal", group: here });
        }
    }
    // the lamp is lit while the key is down: while the call's own level, where it is made, is up
    let keyed = sound_level(signal_h).source_rms > 0.02;
    lit.duck_lamp = if keyed { 1.0 } else { 0.0 };
    if here == "duck" && sample {
        // bus_duck_db follows the dip down its attack and back up its release
        duck_hist.push([t, duck_db, if keyed { 1.0 } else { 0.0 }]);
        if duck_hist.len() > 320 { duck_hist.remove(0); }
    }
    set_scale(get_entity("duck_gauge"), 1.0, max(amp_of(duck_db), 0.02), 1.0);
    shine(get_entity("duck_gauge_fill"), [0.80, 0.42, 1.0], 0.4 + 2.6 * light_of(bus_lv.music));

    // =================================================================
    //  11  The bell jar
    // =================================================================
    if here == "lowpass" {
        if entered { strike_next = t + 1.0; }
        let down = jar_down;
        if act { jar_touched = true; down = !down; }
        if !jar_touched { down = u > 2.6 && u < 9.0; }
        if down != jar_down {
            // one call: the mixer glides the cutoff, evenly in pitch, and the jar follows it down
            jar_down = down;
            bus_cut_set.bells = if down { 500.0 } else { 20000.0 };
            set_bus_lowpass("bells", bus_cut_set.bells, 2.2);
        }
        if t >= strike_next {
            let p = ex_world(tour, 7, 0.2, 0.9, 0.0);
            strike_h = play_sound_at("bell", p[0], p[1], p[2], #{ volume: 0.7, pitch: 1.498, bus: "bells", min_distance: 3.0, max_distance: 40.0, group: here });
            strike_next = t + 1.1;
        }
        // then the glass goes round everything: the master low-pass
        let m = if !jar_touched && u > 11.4 && u < 14.2 { 700.0 } else { 20000.0 };
        if m != master_set { master_set = m; set_audio_lowpass(m, 0.4); }
    }
    // the jar is the cutoff: 20 kHz up, 500 Hz down, even steps to the ear
    jar = clamp01(1.0 - ln(bus_cut.bells / 500.0) / ln(40.0));
    set_position(get_entity("lowpass_jar"), 0.0, 2.3 - 1.52 * jar, 0.0);
    // the bell's own light is the bell before the glass: the low-pass is its bus's, after the source
    let struck = clamp01(1.4 * src(sound_level(strike_h)));
    shine(get_entity("lowpass_bell"), [1.0, 0.84, 0.50], 2.6 * struck);
    lit.lowpass_lamp = 0.25 + 0.5 * struck;

    // =================================================================
    //  12  The organ's chamber, and the far shore
    // =================================================================
    if here == "room" {
        if entered { room_step = -1; room_hist = []; room_marks = []; }
        let clap = act;
        let steps = [2.8, 5.0, 8.0, 11.0, 13.6];
        while room_step + 1 < steps.len() && u >= steps[room_step + 1] {
            room_step += 1;
            if room_step == 0 {
                // the room is the music bus's reverb in the scene file; this is how much of it is heard
                room_wet = num(rm.reverb);
                set_bus_reverb("music", room_wet, 1.5);
                room_marks.push([t, "set_bus_reverb"]);
            }
            if room_step == 1 { clap = true; }
            if room_step == 2 { play_audio(horn); room_marks.push([t, "horn"]); }
            if room_step == 3 {
                // the organ stops short, and what is left is the room
                stop_audio(srcs.organ.id, 0.04);
                srcs.organ.on = false;
                organ_cut = true;
                room_marks.push([t, "stop_audio"]);
            }
            if room_step == 4 { organ_cut = false; room_marks.push([t, "play_audio"]); }
        }
        if clap {
            // dry on sfx, and a second voice of it on shore, where only the echo is heard
            play_sound("clap", #{ volume: 0.8, bus: "sfx", send: "shore", send_volume: num(rm.send), group: here });
            room_marks.push([t, "clap"]);
        }
        if sample {
            room_hist.push([t, bus_lv.music, bus_lv.shore]);
            if room_hist.len() > 400 { room_hist.remove(0); }
        }
    }

    // =================================================================
    //  13  Triggers: the balls put back over their plates every 7 s
    // =================================================================
    // Away from the station the plates' and the gate's triggers are switched
    // off (audio_trigger.enabled, read live): the balls may bounce and the bob
    // swing through, and nothing sounds. The drop is the station's show, so
    // it starts when the tour arrives, or a walker comes near.
    let trig_at = ex_world(tour, 8, 0.0, 1.0, 0.0);
    let trig_want = here == "triggers" || (walking && len3(sub3(cam_p, trig_at)) < 9.0);
    if trig_want != trig_live {
        trig_live = trig_want;
        trig_start = t;
        ball_round = [-1, -1, -1];
        bob_round = -1;
        for id in trig_ids { set_field(id, "audio_trigger", "enabled", trig_live); }
        if trig_live { plate_hits = #{ wood: 0, glass: 0, drum: 0 }; gate_in = 0; gate_out = 0; }
    }
    let bob = get_entity("trig_bob");
    for i in 0..3 {
        let ball = get_entity(`trig_ball_${i}`);
        let x = -2.2 + i.to_float() * 1.05;
        let round = if trig_live { ((t - trig_start - 0.9 * i.to_float()) / 7.0).floor().to_int() } else { -1 };
        let again = trig_live && (reset || act) && here == "triggers";
        if (trig_live && round >= 0 && round != ball_round[i]) || again {
            ball_round[i] = round;
            // a dynamic body is moved at the next step and keeps its velocity, so that is stopped too
            set_position(ball, x, 2.2 + 0.3 * i.to_float(), 0.0);
            set_velocity(ball, 0.0, 0.0, 0.0);
            set_angular_velocity(ball, 0.0, 0.0, 0.0);
        }
    }
    // The pendulum loses its swing to damping in about ten seconds, so it is
    // lifted back every 8 s
    let swing = if trig_live { ((t - trig_start) / 8.0).floor().to_int() } else { -1 };
    if trig_live && (swing != bob_round || (reset && here == "triggers")) {
        bob_round = swing;
        set_position(bob, 1.75 + 1.75 * sin(rad(48.0)), 2.5 - 1.75 * cos(rad(48.0)), -0.55);
        set_rotation(bob, 0.0, 0.0, 48.0);
        set_velocity(bob, 0.0, 0.0, 0.0);
        set_angular_velocity(bob, 0.0, 0.0, 0.0);
    }
    // A plate lights as loud as its trigger is playing: audio_level(entity)
    // is a trigger's sounds too, each as hard as its hit (impulse_volume)
    let names = ["wood", "glass", "drum"];
    let trig = 0.0;
    for i in 0..3 {
        let k = clamp01(1.5 * src(audio_level(trig_ids[i])));
        shine(get_entity(`trig_plate_${names[i]}`), [0.92, 0.94, 1.0], 2.2 * k);
        trig = max(trig, k);
    }
    let gate_k = clamp01(1.4 * src(audio_level(trig_ids[3])));
    shine(get_entity("trig_gate_top"), [0.92, 0.94, 1.0], 3.0 * gate_k);
    let handbell = get_entity("trig_handbell");
    shine(handbell, [1.0, 0.84, 0.50], 2.6 * clamp01(1.4 * src(audio_level(handbell))));
    lit.triggers_lamp = 0.3 + 0.5 * max(trig, gate_k);

    // =================================================================
    //  14  The clock
    // =================================================================
    // the click track starts when its station does (play_audio), so this is 0 on its first mixed frame
    let clock_live = audio_position(srcs.clock.id);
    clock_pos = if clock_live < 0.0 { 0.0 } else { clock_live };
    if here == "clock" {
        // the frame sum is set level with the sound once it is well under way, then adds up delta_time
        if clock_sum < 0.0 { if u > 1.5 && clock_live >= 0.0 { clock_sum = clock_pos; } } else { clock_sum += dt; }
        if clock_stalled && !clock_stepped && dt < 0.1 && clock_stalls > 0 && u > 7.0 && u < 7.2 {
            // the frame after a half-second stall was no longer than any other: game time is stepped here
            clock_stepped = true;
        }
        if act || (!clock_stalled && u > 7.0) {
            // a frame that takes half a second: the sound plays on, and the
            // frame after is handed 0.25 s of delta_time, the most Flint gives
            clock_stalled = true;
            clock_stalls += 1;
            stall(0.5);
        }
    }
    let step_a = (clock_pos / 0.125).floor().to_int() % 16;
    let step_d = if clock_sum < 0.0 { -1 } else { ((clock_sum % 2.0) / 0.125).floor().to_int() % 16 };
    let on_clock = clock_live >= 0.0 && (here == "clock" || here == "walk");
    for i in 0..16 {
        let a = if on_clock && i == step_a { 3.0 } else { 0.0 };
        let d = if here == "clock" && i == step_d { 3.0 } else { 0.0 };
        shine(get_entity(`clock_a_${pad2(i)}`), [0.30, 1.0, 0.55], a);
        shine(get_entity(`clock_d_${pad2(i)}`), [1.0, 0.60, 0.20], d);
    }
    lit.clock_lamp = 0.3 + 0.6 * clamp01(1.2 * src(audio_level(srcs.clock.id)));

    // =================================================================
    //  15  The bench
    // =================================================================
    let benches = tour.bench;
    let nb = benches.len();
    if here == "bench" {
        if is_action_just_pressed("bench_up") { bench_key = (bench_key + nb - 1) % nb; bench_touched = true; }
        if is_action_just_pressed("bench_down") { bench_key = (bench_key + 1) % nb; bench_touched = true; }
        if is_action_just_pressed("bench_more") && bench_at[bench_key] < benches[bench_key].values.len() - 1 { bench_at[bench_key] += 1; bench_touched = true; }
        if is_action_just_pressed("bench_less") && bench_at[bench_key] > 0 { bench_at[bench_key] -= 1; bench_touched = true; }
        if act { bench_play = true; bench_touched = true; }
        if reset || entered { for i in 0..nb { bench_at[i] = benches[i].at.to_int(); } }
        if reset { bench_touched = true; }
        if !bench_touched && u > flight {
            let steps = tour.bench_demo.steps;
            while bench_step + 1 < steps.len() && u >= num(steps[bench_step + 1][0]) {
                bench_step += 1;
                let step = steps[bench_step];
                for i in 0..nb { if benches[i].key == step[1] { bench_key = i; bench_at[i] = step[2].to_int(); } }
                if step[3] { bench_play = true; }
            }
        }
    }
    if bench_play && here == "bench" {
        bench_play = false;
        let v = #{};
        for i in 0..nb { v[benches[i].key] = bench_value(benches[i], bench_at[i]); }
        // a loop still playing is stopped: one sound at a time on the bench
        if bench != () && bench.looped { stop_sound(bench.h, 0.3); }
        for b in bus_names {
            let hz = if b == v.bus { v.bus_lowpass } else { 20000.0 };
            if bus_cut_set[b] != hz { bus_cut_set[b] = hz; set_bus_lowpass(b, hz, 0.1); }
        }
        let o = #{ volume: v.volume, pitch: v.pitch, looping: v.looping, bus: v.bus, group: here };
        let opts = `volume: ${v.volume}, pitch: ${v.pitch}`;
        if v.looping { opts += ", looping: true"; }
        opts += `, bus: "${v.bus}"`;
        if v.send != "none" { o.send = v.send; o.send_volume = num(rm.send); opts += `, send: "${v.send}", send_volume: ${num(rm.send)}`; }
        let h = 0;
        if v.placed {
            // `distance` metres from where the camera stands, out along the line through the plinth
            bench_pos = ex_world(tour, 10, 0.0, 1.5, num(stations[idx].dist) - v.distance);
            o.min_distance = v.min_distance;
            o.max_distance = v.max_distance;
            o.rolloff = v.rolloff;
            h = play_sound_at(v.sound, bench_pos[0], bench_pos[1], bench_pos[2], o);
            bench_note = `play_sound_at("${v.sound}", ${fmt1(bench_pos[0])}, ${fmt1(bench_pos[1])}, ${fmt1(bench_pos[2])}, #{ ${opts}, min_distance: ${v.min_distance}, max_distance: ${v.max_distance}, rolloff: ${v.rolloff} })`;
            let a = falloff(v.distance, v.min_distance, v.max_distance, v.rolloff);
            bench_result = if a <= 0.0 && !v.looping { `${v.distance} m: past max_distance, so it was never started` }
                else { `${v.distance} m: the falloff makes it ${db_text(a)} of its volume` };
        } else {
            h = play_sound(v.sound, o);
            bench_note = `play_sound("${v.sound}", #{ ${opts} })`;
            bench_result = "no place: the same in both ears, wherever the camera is";
        }
        if v.bus_lowpass < 20000.0 { bench_result += `  ·  set_bus_lowpass("${v.bus}", ${v.bus_lowpass})`; }
        bench = #{ h: h, name: v.sound, looped: v.looping };
        bench_peak = 0.0;
        set_position(lamps.bench_lamp.id, bench_pos[0], bench_pos[1], bench_pos[2]);
    }
    if bench != () && here == "bench" {
        // one reading, both ends: the sound where it is made (the lamp), and what
        // the mixer made of it for this listener (its loudest sample so far)
        let m = sound_level(bench.h);
        lit.bench_lamp = src(m);
        if m.peak > bench_peak { bench_peak = m.peak; }
    }

    // --- Every lamp at its level ---
    for n in lamps.keys() { glow(lamps[n], clamp01(lit[n])); }

    // =================================================================
    //  The live readout
    // =================================================================
    readout = "";
    if here == "soundings" {
        readout = `${ring_n} bells rung (play_sound_on)  ·  sounds_playing() ${heard_n}  ·  the horn every ${num(pl.horn_every).to_int()} s from 220 m (an audio_source, send: "shore"), its echo ${num(rm.echo_time)} s behind`;
    } else if here == "source" {
        let a = falloff(beacon_d, num(pl.beacon_min), num(pl.beacon_max), 2.0);
        readout = `${fmt1(beacon_d)} m from the beacon  ·  ${db_text(a)}`;
        readout += if beacon_culled { "  ·  paused, out of earshot" } else if beacon_d <= num(pl.beacon_min) { "  ·  inside min_distance: full volume" } else { "" };
    } else if here == "rolloff" {
        let d = len3(sub3(ex_world(tour, 1, 0.0, 1.95, 0.0), cam_p));
        readout = `${fmt1(d)} m away`;
        for i in 0..3 { readout += `  ·  rolloff ${num(pl.rolloffs[i])}: ${db_text(falloff(d, num(pl.ping_min), num(pl.ping_max), num(pl.rolloffs[i])))}`; }
    } else if here == "ears" {
        // the world bus's two sides, as the mixer measured them: the tender, over a little sea
        let w = bus_level("world");
        ears_lr = [w.rms_left, w.rms_right];
        let d = len3(sub3([tx, 1.0, tz], cam_p));
        readout = `the tender ${fmt1(d)} m off  ·  left ${db_text(ears_lr[0])}  ·  right ${db_text(ears_lr[1])}  ·  bus_level("world")  ·  audio_source.pitch ${fmt2(tender_pitch)}`;
    } else if here == "passing" {
        if cutter == () {
            readout = "the cutter is turning round";
        } else {
            // the mixer's rate beside what a listener standing still should hear: c / (c - closing speed)
            let ratio = if cutter.doppler > 0.0 { 343.0 / (343.0 - cutter_v) } else { 1.0 };
            readout = `doppler: ${cutter.doppler.to_int()}  ·  ${fmt1(cutter_d)} m off, ${if cutter_v >= 0.0 { "closing" } else { "parting" }} at ${fmt1(abs(cutter_v))} m/s  ·  sound_heard_pitch ${fmt3(cutter_heard)}, ${fmt2(12.0 * ln(cutter_heard) / ln(2.0))} semitones  ·  c / (c - v) says ${fmt3(ratio)}`;
        }
    } else if here == "carillon" {
        readout = last_call;
    } else if here == "loops" {
        readout = `sound_volume: rain ${fmt2(rain.vol)}, wind ${fmt2(wind.vol)}  ·  the queue: ${calls.len()} waiting`;
        if speaking != () && call_lit >= 0 { readout += `, is_sound_playing(${speaking.h}) ${is_sound_playing(speaking.h)}`; }
        let mine = playing_sounds(#{ group: "loops" }).len();
        readout += `  ·  ${mine} playing in the group "loops"`;
    } else if here == "pitch" {
        readout = `set_sound_pitch(${rotor}, ${rotor_goal}, 1.2)  ·  sound_pitch ${fmt2(rotor_pitch)}, ${fmt1(12.0 * ln(rotor_pitch) / ln(2.0))} semitones  ·  the tender's audio_source.pitch ${fmt2(tender_pitch)}`;
    } else if here == "buses" {
        let b = bus_names[desk_key];
        readout = `set_bus_volume("${b}", ${fmt2(bus_set[b])}, 0.6)  ·  bus_volume ${fmt2(bus_vol[b])}  ·  bus_level ${db_text(bus_lv[b])}`;
        if bus_user.music < 1.0 { readout += `  ·  your music volume ${fmt2(bus_user.music)} (set_user_bus_volume)`; }
    } else if here == "duck" {
        let calling = sounds_playing("signal");
        readout = `sounds_playing("signal") ${calling}  ·  bus_duck_db("music") ${fmt1(duck_db)} dB  ·  bus_level("music") ${db_text(bus_lv.music)}  ·  attack 0.08 s, release 0.8 s`;
    } else if here == "lowpass" {
        readout = `set_bus_lowpass("bells", ${bus_cut_set.bells.round().to_int()}, 2.2)  ·  bus_lowpass("bells") ${bus_cut.bells.round().to_int()} Hz  ·  set_audio_lowpass(${master_set.round().to_int()}, 0.4)`;
    } else if here == "room" {
        readout = `set_bus_reverb("music", ${fmt1(room_wet)}, 1.5)  ·  bus_level: music ${db_text(bus_lv.music)}, shore ${db_text(bus_lv.shore)}  ·  the echo: ${num(rm.echo_time)} s, feedback ${num(rm.echo_feedback)}`;
    } else if here == "triggers" {
        let sounding = playing_sounds(#{ kind: "trigger" }).len();
        readout = `on_collision: knock ${plate_hits.wood}, plink ${plate_hits.glass}, thud ${plate_hits.drum}  ·  the last hit ${fmt2(last_impulse)} N s  ·  on_enter ${gate_in}, on_exit ${gate_out}  ·  on_interact ${handbell_n}  ·  ${sounding} sounding`;
    } else if here == "clock" {
        let drift = if clock_sum < 0.0 { 0.0 } else { ((clock_sum - clock_pos + 1.0) % 2.0) - 1.0 };
        let ms = (drift * -1000.0).round().to_int();
        readout = `audio_position ${fmt3(clock_pos)} s  ·  summed delta_time ${if clock_sum < 0.0 { "-" } else { fmt3(clock_sum % 2.0) }} s  ·  the sum is ${if ms >= 0 { `${ms} ms behind` } else { `${-ms} ms ahead` }}`;
        let lat = audio_output_latency();
        readout += if lat < 0.0 { "  ·  audio_output_latency -1 (the desktop doesn't say)" } else { `  ·  heard ${(lat * 1000.0).round().to_int()} ms after it is mixed` };
    } else if here == "bench" {
        readout = if bench_note == "" { "Space plays it" } else { `${bench_result}  ·  sound_level's peak so far ${db_text(bench_peak)}` };
    } else if here == "walk" {
        readout = "";
    }
}

// ---------------------------------------------------------------------
//  The frame: the rings on the deck, the words, the plots, the meters
// ---------------------------------------------------------------------

// A circle on the deck round (cx, cz), drawn in the world
fn ring_3d(cx, y, cz, r, col, a, thick) {
    let n = 56;
    for i in 0..n {
        let a0 = 2.0 * 3.14159265 * i.to_float() / n.to_float();
        let a1 = 2.0 * 3.14159265 * (i + 1).to_float() / n.to_float();
        draw_line_3d(cx + r * sin(a0), y, cz + r * cos(a0), cx + r * sin(a1), y, cz + r * cos(a1), col[0], col[1], col[2], a, thick);
    }
}

// A panel's dark glass
fn panel(x, y, w, h, a) {
    draw_rect(x, y, w, h, #{ color: [0.02, 0.035, 0.06, 0.66 * a], rounding: [12.0, 12.0, 12.0, 12.0], layer: 4 });
}

// A level on a meter: -60 dB at one end, 0 dB at the other
fn bar_of(a) { clamp01((db_of(a) + 60.0) / 60.0) }

fn on_draw_ui() {
    if stations.len() == 0 { return; }
    // The HUD is laid out in points and anchored to the screen's edges. A
    // take is filmed 1280 points wide whatever its pixels (the shot list's
    // points_wide), so the films and the docs' stills show one layout.
    let w = screen_width();
    let h = screen_height();
    let t = total_time();
    let st = stations[idx];
    let u = t - st_start;
    let flight = num(tour.tour.flight);
    let here = if walking { "walk" } else { st.id };
    let pl = tour.place;
    let deck = num(tour.tour.deck);

    let ink = [0.90, 0.94, 1.0];
    let amber = [1.0, 0.66, 0.26];
    let green = [0.30, 1.0, 0.55];
    let violet = [0.80, 0.50, 1.0];
    let blue = [0.40, 0.68, 1.0];
    let teal = [0.35, 0.85, 0.90];
    let shadow = [0.0, 1.0, 0.0, 0.0, 0.0, 0.6];
    let cols = #{ sfx: [0.92, 0.94, 1.0], music: violet, world: amber, weather: blue, bells: [1.0, 0.84, 0.50], shore: teal, signal: green };
    let rm = tour.room;

    // --- In the world: the beacon's two distances, drawn on the deck ---
    if here == "source" || here == "walk" {
        let p = ex_world(tour, 0, 0.0, 0.0, 0.0);
        ring_3d(p[0], deck + 0.05, p[2], num(pl.beacon_min), amber, 0.95, 2.5);
        ring_3d(p[0], deck + 0.05, p[2], num(pl.beacon_max), amber, 0.5, 1.5);
    }

    if !captions { return; }

    draw_text(32.0, 26.0, "S O U N D I N G S", 15.0, #{ color: [ink[0], ink[1], ink[2], 0.92], layer: 6, spacing: 1.0, shadow: shadow });
    draw_text(32.0, 46.0, "the audio package  ·  every lamp here is a sound, and every meter is the mixer's own reading", 11.0,
        #{ color: [ink[0], ink[1], ink[2], 0.72], layer: 6, shadow: shadow });

    // The words fade in once the flight lands
    let a = if walking { 0.0 } else { ease((u - flight * 0.6) / 1.0) };
    if a > 0.0 {
        let lines = st.lines;
        // the readout, broken at its dots where the panel is narrower than it
        let reads = [];
        if readout != "" {
            let line = "";
            for part in readout.split("  ·  ") {
                let longer = if line == "" { part } else { line + "  ·  " + part };
                if line != "" && measure_text(longer, 12.0, #{ font: "monospace" }).width > w * 0.6 - 60.0 {
                    reads.push(line);
                    line = part;
                } else {
                    line = longer;
                }
            }
            reads.push(line);
        }
        let panel_h = 76.0 + 20.0 * lines.len().to_float() + 10.0 + 17.0 * max(reads.len(), 1).to_float();
        let y0 = h - panel_h - 34.0;
        draw_rect(0.0, y0 - 18.0, w * 0.6, panel_h + 52.0,
            #{ color: [0.02, 0.035, 0.06, 0.66 * a], rounding: [0.0, 18.0, 0.0, 0.0], layer: 4 });
        draw_text(34.0, y0, `${pad2(idx + 1)}  /  ${stations.len()}`, 11.0, #{ color: [amber[0], amber[1], amber[2], 0.95 * a], layer: 6, spacing: 1.5 });
        draw_text(34.0, y0 + 16.0, st.title, 30.0, #{ color: [ink[0], ink[1], ink[2], a], layer: 6 });
        let y = y0 + 60.0;
        for line in lines {
            draw_text(34.0, y, line, 14.5, #{ color: [ink[0], ink[1], ink[2], 0.88 * a], layer: 6 });
            y += 20.0;
        }
        if reads.len() > 0 {
            draw_line(34.0, y + 8.0, 70.0, y + 8.0, #{ color: [amber[0], amber[1], amber[2], 0.85 * a], thickness: 1.5, layer: 6 });
            for i in 0..reads.len() {
                draw_text(34.0, y + 16.0 + 17.0 * i.to_float(), reads[i], 12.0, #{ color: [1.0, 0.86, 0.62, 0.96 * a], font: "monospace", layer: 6 });
            }
        }
    }

    // The panels sit top right, under the ticks
    let pw = 430.0;
    let ph = 190.0;
    let px = w - pw - 34.0;
    let py = 84.0;

    // --- 2 and 3: loudness against distance ---
    if (here == "source" || here == "rolloff") && a > 0.0 {
        let mn = if here == "source" { num(pl.beacon_min) } else { num(pl.ping_min) };
        let mx = if here == "source" { num(pl.beacon_max) } else { num(pl.ping_max) };
        let span = mx * 1.15;
        let rolls = if here == "source" { [2.0] } else { [num(pl.rolloffs[0]), num(pl.rolloffs[1]), num(pl.rolloffs[2])] };
        let tints = if here == "source" { [amber] } else { [green, ink, amber] };
        let from = if here == "source" { ex_world(tour, 0, 0.0, 2.22, 0.0) } else { ex_world(tour, 1, 0.0, 1.95, 0.0) };
        let d = len3(sub3(from, cam_p));
        panel(px - 14.0, py - 14.0, pw + 28.0, ph + 58.0, a);
        // the axes: 0 dB at the top, -60 at the bottom; metres along
        draw_line(px, py, px, py + ph, #{ color: [ink[0], ink[1], ink[2], 0.3 * a], layer: 5 });
        draw_line(px, py + ph, px + pw, py + ph, #{ color: [ink[0], ink[1], ink[2], 0.3 * a], layer: 5 });
        for m in [mn, mx] {
            let x = px + m / span * pw;
            draw_line(x, py, x, py + ph, #{ color: [amber[0], amber[1], amber[2], 0.35 * a], layer: 5 });
        }
        draw_text(px + mn / span * pw + 4.0, py + ph + 6.0, `min ${mn} m`, 10.5, #{ color: [ink[0], ink[1], ink[2], 0.7 * a], font: "monospace", layer: 6 });
        draw_text(px + mx / span * pw - 4.0, py + ph + 6.0, `max ${mx} m`, 10.5, #{ color: [ink[0], ink[1], ink[2], 0.7 * a], font: "monospace", align: "right", layer: 6 });
        draw_text(px + 6.0, py + 2.0, "0 dB", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.6 * a], font: "monospace", layer: 6 });
        draw_text(px + 6.0, py + ph - 14.0, "-60 dB", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.6 * a], font: "monospace", layer: 6 });
        for c in 0..rolls.len() {
            let n = 60;
            let last = ();
            for i in 0..(n + 1) {
                let dd = span * i.to_float() / n.to_float();
                let db = db_of(falloff(dd, mn, mx, rolls[c]));
                let pt = [px + dd / span * pw, py - db / 60.0 * ph];
                if last != () { draw_line(last[0], last[1], pt[0], pt[1], #{ color: [tints[c][0], tints[c][1], tints[c][2], 0.9 * a], thickness: 2.0, layer: 6 }); }
                last = pt;
            }
            // where the listener is on this curve
            let db = db_of(falloff(d, mn, mx, rolls[c]));
            draw_circle(px + min(d, span) / span * pw, py - db / 60.0 * ph, 5.0, #{ color: [tints[c][0], tints[c][1], tints[c][2], a], layer: 7 });
            if here == "rolloff" {
                draw_text(px + pw - 6.0, py + 4.0 + 15.0 * c.to_float(), `rolloff ${rolls[c]}`, 10.5, #{ color: [tints[c][0], tints[c][1], tints[c][2], 0.95 * a], font: "monospace", align: "right", layer: 6 });
            }
        }
        draw_text(px, py + ph + 24.0, "what the listener hears of it, by distance:  -60 * r^rolloff dB", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.65 * a], font: "monospace", layer: 6 });
    }

    // --- 4: the mole from above, the listener, the tender ---
    if here == "ears" && a > 0.0 {
        let size = 250.0;
        let cx = w - 34.0 - size / 2.0;
        let cy = py + size / 2.0;
        let scale = size / 2.0 / 52.0;
        push_clip(cx - size / 2.0, py, size, size);
        panel(cx - size / 2.0 - 14.0, py - 14.0, size + 28.0, size + 46.0, a);
        // turned so the way the camera faces is up: what is right of the
        // listener on the map is in the right ear
        let fl = sqrt(cam_f[0] * cam_f[0] + cam_f[2] * cam_f[2]);
        let fx = cam_f[0] / fl;
        let fz = cam_f[2] / fl;
        let mx = cx - (-cam_p[0] * fz + cam_p[2] * fx) * scale;
        let my = cy + (cam_p[0] * fx + cam_p[2] * fz) * scale;
        draw_circle(mx, my, 17.5 * scale, #{ color: [0.25, 0.28, 0.34, 0.8 * a], layer: 5 });
        draw_circle_outline(mx, my, num(pl.tender_ring) * scale, #{ color: [ink[0], ink[1], ink[2], 0.18 * a], thickness: 1.0, layer: 5 });
        draw_polygon([[cx, cy - 11.0], [cx - 5.0, cy + 4.0], [cx + 5.0, cy + 4.0]], #{ color: [ink[0], ink[1], ink[2], a], layer: 7 });
        let tp = get_world_position(get_entity("tender"));
        let dx = tp.x - cam_p[0];
        let dz = tp.z - cam_p[2];
        let bx = cx + (-dx * fz + dz * fx) * scale;
        let by = cy - (dx * fx + dz * fz) * scale;
        draw_line(cx, cy, bx, by, #{ color: [amber[0], amber[1], amber[2], 0.3 * a], thickness: 1.0, layer: 6 });
        draw_circle(bx, by, 5.0, #{ color: [amber[0], amber[1], amber[2], a], layer: 7 });
        pop_clip();
        draw_text(cx - size / 2.0, py + size + 8.0, "from above, facing up", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.65 * a], font: "monospace", layer: 6 });
    }

    // --- 6: the rows rung so far ---
    if here == "carillon" && a > 0.0 {
        panel(px + 170.0, py - 14.0, pw - 156.0, 196.0, a);
        draw_text(px + 186.0, py - 2.0, "plain hunt on eight", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.65 * a], font: "monospace", layer: 6 });
        let y = py + 18.0;
        for r in rows_shown {
            let said = "";
            for b in r { said += `${b} `; }
            draw_text(px + 186.0, y, said, 14.0, #{ color: [ink[0], ink[1], ink[2], 0.6 * a], font: "monospace", layer: 6 });
            y += 19.0;
        }
        for i in 0..8 {
            let on = i < row_at;
            draw_text(px + 186.0 + 16.9 * i.to_float(), y, `${row[i]}`, 14.0,
                #{ color: if on { [1.0, 0.84, 0.50, a] } else { [ink[0], ink[1], ink[2], 0.3 * a] }, font: "monospace", layer: 6 });
        }
    }

    // --- 7: the two fades, as the mixer has them ---
    if here == "loops" && a > 0.0 && loop_hist.len() > 2 {
        panel(px - 14.0, py - 14.0, pw + 28.0, ph + 40.0, a);
        let n = loop_hist.len();
        let t0 = loop_hist[0][0];
        let span = max(loop_hist[n - 1][0] - t0, 4.0);
        draw_line(px, py + ph, px + pw, py + ph, #{ color: [ink[0], ink[1], ink[2], 0.3 * a], layer: 5 });
        for c in 0..2 {
            let tint = if c == 0 { blue } else { [0.75, 0.88, 0.95] };
            for i in 1..n {
                let p0 = loop_hist[i - 1];
                let p1 = loop_hist[i];
                draw_line(px + (p0[0] - t0) / span * pw, py + ph - p0[c + 1] * ph, px + (p1[0] - t0) / span * pw, py + ph - p1[c + 1] * ph,
                    #{ color: [tint[0], tint[1], tint[2], 0.95 * a], thickness: 2.0, layer: 6 });
            }
        }
        draw_text(px, py + ph + 8.0, "sound_volume(handle):  rain   wind   along their 2.5 s fades", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.65 * a], font: "monospace", layer: 6 });
    }

    // --- 8: the pitch, as the mixer has it ---
    if here == "pitch" && a > 0.0 && pitch_hist.len() > 2 {
        panel(px - 14.0, py - 14.0, pw + 28.0, ph + 40.0, a);
        let n = pitch_hist.len();
        let t0 = pitch_hist[0][0];
        let span = max(pitch_hist[n - 1][0] - t0, 4.0);
        // an octave a third of the panel: 0.5, 1, 2
        for k in 0..3 {
            let y = py + ph - (0.15 + 0.35 * k.to_float()) * ph;
            draw_line(px, y, px + pw, y, #{ color: [ink[0], ink[1], ink[2], 0.18 * a], layer: 5 });
            draw_text(px + 4.0, y - 14.0, ["0.5", "1", "2"][k], 10.5, #{ color: [ink[0], ink[1], ink[2], 0.6 * a], font: "monospace", layer: 6 });
        }
        for i in 1..n {
            let p0 = pitch_hist[i - 1];
            let p1 = pitch_hist[i];
            let y0 = py + ph - (0.5 + 0.35 * ln(p0[1]) / ln(2.0)) * ph;
            let y1 = py + ph - (0.5 + 0.35 * ln(p1[1]) / ln(2.0)) * ph;
            draw_line(px + (p0[0] - t0) / span * pw, y0, px + (p1[0] - t0) / span * pw, y1, #{ color: [amber[0], amber[1], amber[2], 0.95 * a], thickness: 2.0, layer: 6 });
        }
        draw_text(px, py + ph + 8.0, "sound_pitch(handle), in octaves, along its 1.2 s glides", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.65 * a], font: "monospace", layer: 6 });
    }

    // --- 9: the buses as a tree, each with what the mixer says of it ---
    if here == "buses" && a > 0.0 {
        let rowh = 21.0;
        panel(px - 14.0, py - 14.0, pw + 28.0, rowh * 8.0 + 40.0, a);
        draw_text(px, py - 2.0, "main", 12.0, #{ color: [ink[0], ink[1], ink[2], 0.8 * a], font: "monospace", layer: 6 });
        // the whole mix, the louder side
        let top = max(meter[0], meter[1]);
        draw_rect(px + 150.0, py + 1.0, 190.0, 10.0, #{ color: [ink[0], ink[1], ink[2], 0.12 * a], layer: 5 });
        draw_rect(px + 150.0, py + 3.0, 190.0 * bar_of(top), 6.0, #{ color: [ink[0], ink[1], ink[2], a], layer: 7 });
        draw_text(px + pw, py - 2.0, db_text(top), 11.0, #{ color: [ink[0], ink[1], ink[2], 0.75 * a], font: "monospace", align: "right", layer: 6 });
        let y = py + rowh;
        for i in 0..bus_names.len() {
            let b = bus_names[i];
            let child = bus_parent[b] != "master";
            let x = px + if child { 44.0 } else { 16.0 };
            let on = i == desk_key;
            let c = cols[b];
            draw_line(x - 10.0, y - rowh + 16.0, x - 10.0, y + 8.0, #{ color: [ink[0], ink[1], ink[2], 0.3 * a], layer: 5 });
            draw_line(x - 10.0, y + 8.0, x - 2.0, y + 8.0, #{ color: [ink[0], ink[1], ink[2], 0.3 * a], layer: 5 });
            draw_text(x, y, if on { `> ${b}` } else { `  ${b}` }, 12.0, #{ color: [c[0], c[1], c[2], if on { a } else { 0.8 * a }], font: "monospace", layer: 6 });
            // bus_volume (the pale bar), and bus_level over it: -60 dB to 0 dB
            let bx = px + 150.0;
            let bw = 190.0;
            draw_rect(bx, y + 3.0, bw, 10.0, #{ color: [ink[0], ink[1], ink[2], 0.12 * a], layer: 5 });
            draw_rect(bx, y + 3.0, bw * clamp01(bus_vol[b]), 10.0, #{ color: [c[0], c[1], c[2], 0.30 * a], layer: 6 });
            draw_rect(bx, y + 5.0, bw * bar_of(bus_lv[b]), 6.0, #{ color: [c[0], c[1], c[2], a], layer: 7 });
            let note = db_text(bus_lv[b]);
            if b == tour.duck.bus && duck_db < -0.05 { note = `duck ${fmt1(duck_db)}  ${note}`; }
            draw_text(px + pw, y, note, 11.0, #{ color: [ink[0], ink[1], ink[2], 0.75 * a], font: "monospace", align: "right", layer: 6 });
            y += rowh;
        }
        draw_text(px, y + 6.0, "bus_volume (pale) and bus_level (bright) of each bus", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.65 * a], font: "monospace", layer: 6 });
    }

    // --- 10: the music bus's dip, as bus_duck_db gives it ---
    if here == "duck" && a > 0.0 && duck_hist.len() > 2 {
        panel(px - 14.0, py - 14.0, pw + 28.0, ph + 40.0, a);
        let n = duck_hist.len();
        let t0 = duck_hist[0][0];
        let span = max(duck_hist[n - 1][0] - t0, 6.0);
        draw_line(px, py + 20.0, px + pw, py + 20.0, #{ color: [ink[0], ink[1], ink[2], 0.2 * a], layer: 5 });
        draw_text(px + 4.0, py + 4.0, "0 dB", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.6 * a], font: "monospace", layer: 6 });
        draw_text(px + 4.0, py + 20.0 + 12.0 / 16.0 * (ph - 50.0) - 14.0, "-12 dB", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.6 * a], font: "monospace", layer: 6 });
        for i in 1..n {
            let p0 = duck_hist[i - 1];
            let p1 = duck_hist[i];
            let x0 = px + (p0[0] - t0) / span * pw;
            let x1 = px + (p1[0] - t0) / span * pw;
            draw_line(x0, py + 20.0 - p0[1] / 16.0 * (ph - 50.0), x1, py + 20.0 - p1[1] / 16.0 * (ph - 50.0),
                #{ color: [violet[0], violet[1], violet[2], 0.95 * a], thickness: 2.0, layer: 6 });
            // the key, down
            if p1[2] > 0.5 { draw_rect(x0, py + ph - 14.0, max(x1 - x0, 1.0), 10.0, #{ color: [green[0], green[1], green[2], 0.95 * a], layer: 6 }); }
        }
        draw_text(px, py + ph + 8.0, "bus_duck_db(\"music\"), and the signal lamp's key", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.65 * a], font: "monospace", layer: 6 });
    }

    // --- 11: what each low-pass lets through, 20 Hz to 20 kHz ---
    if here == "lowpass" && a > 0.0 {
        panel(px - 14.0, py - 14.0, pw + 28.0, ph + 40.0, a);
        draw_line(px, py + ph, px + pw, py + ph, #{ color: [ink[0], ink[1], ink[2], 0.3 * a], layer: 5 });
        for f in [100.0, 1000.0, 10000.0] {
            let x = px + ln(f / 20.0) / ln(1000.0) * pw;
            draw_line(x, py, x, py + ph, #{ color: [ink[0], ink[1], ink[2], 0.14 * a], layer: 5 });
            draw_text(x + 4.0, py + ph - 14.0, if f < 1000.0 { "100 Hz" } else if f < 10000.0 { "1 kHz" } else { "10 kHz" }, 10.5,
                #{ color: [ink[0], ink[1], ink[2], 0.6 * a], font: "monospace", layer: 6 });
        }
        let curves = [[bus_cut.bells, [1.0, 0.84, 0.50]], [master_set, ink]];
        for c in 0..2 {
            let fc = curves[c][0];
            let tint = curves[c][1];
            let last = ();
            for i in 0..61 {
                let f = 20.0 * 1000.0 ** (i.to_float() / 60.0);
                let db = max(db_of(lowpass_gain(f, fc)), -36.0);
                let pt = [px + i.to_float() / 60.0 * pw, py + 12.0 - db / 36.0 * (ph - 12.0) + 3.0 * c.to_float()];
                if last != () { draw_line(last[0], last[1], pt[0], pt[1], #{ color: [tint[0], tint[1], tint[2], if c == 0 { 0.95 * a } else { 0.6 * a }], thickness: 2.0, layer: 6 }); }
                last = pt;
            }
        }
        draw_text(px, py + ph + 8.0, "let through:  the bells bus, at bus_lowpass(\"bells\")   the whole mix", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.65 * a], font: "monospace", layer: 6 });
    }

    // --- 14: the two clocks, and how far apart ---
    if here == "clock" && a > 0.0 {
        panel(px - 14.0, py - 14.0, pw + 28.0, 118.0, a);
        let cell = pw / 16.0;
        let step_a = (clock_pos / 0.125).floor().to_int() % 16;
        let step_d = if clock_sum < 0.0 { -1 } else { ((clock_sum % 2.0) / 0.125).floor().to_int() % 16 };
        for i in 0..16 {
            let big = i % 4 == 0;
            draw_rect(px + cell * i.to_float() + 2.0, py + 4.0, cell - 4.0, 22.0,
                #{ color: if i == step_a { [green[0], green[1], green[2], a] } else { [ink[0], ink[1], ink[2], if big { 0.22 * a } else { 0.1 * a }] }, rounding: [3.0, 3.0, 3.0, 3.0], layer: 6 });
            draw_rect(px + cell * i.to_float() + 2.0, py + 50.0, cell - 4.0, 22.0,
                #{ color: if i == step_d { [amber[0], amber[1], amber[2], a] } else { [ink[0], ink[1], ink[2], if big { 0.22 * a } else { 0.1 * a }] }, rounding: [3.0, 3.0, 3.0, 3.0], layer: 6 });
        }
        draw_text(px, py + 30.0, "audio_position(source)", 10.5, #{ color: [green[0], green[1], green[2], 0.9 * a], font: "monospace", layer: 6 });
        draw_text(px, py + 76.0, "delta_time, summed", 10.5, #{ color: [amber[0], amber[1], amber[2], 0.9 * a], font: "monospace", layer: 6 });
        // a take or a playtest steps game time: the mixer is on it too, so a slow frame costs nothing
        let said = if clock_stepped { "stepped: every frame is the same length" } else if clock_stalls == 1 { "1 long frame" } else { `${clock_stalls} long frames` };
        draw_text(px + pw, py + 76.0, said, 10.5, #{ color: [ink[0], ink[1], ink[2], 0.6 * a], font: "monospace", align: "right", layer: 6 });
    }

    // --- 15: the bench's keys and values, and the call ---
    if here == "bench" && a > 0.0 {
        let nb = tour.bench.len();
        let x = w - 330.0;
        let y = 100.0;
        panel(x - 16.0, y - 14.0, 312.0, 22.0 * nb.to_float() + 28.0, a);
        for i in 0..nb {
            let b = tour.bench[i];
            let on = i == bench_key;
            let col = if on { [amber[0], amber[1], amber[2], a] } else { [ink[0], ink[1], ink[2], 0.7 * a] };
            let yy = y + 22.0 * i.to_float();
            draw_text(x, yy, if on { `> ${b.key}` } else { `  ${b.key}` }, 12.0, #{ color: col, font: "monospace", layer: 6 });
            draw_text(x + 280.0, yy, bench_text(b, bench_at[i]), 12.0, #{ color: col, font: "monospace", align: "right", layer: 6 });
        }
        if bench_note != "" {
            let m = measure_text(bench_note, 11.5, #{ font: "monospace" });
            let nx = w - 34.0 - m.width;
            panel(nx - 14.0, y + 22.0 * nb.to_float() + 26.0, m.width + 28.0, 34.0, a);
            draw_text(nx, y + 22.0 * nb.to_float() + 36.0, bench_note, 11.5, #{ color: [1.0, 0.86, 0.62, a], font: "monospace", layer: 6 });
        }
    }

    // --- 5: the pitch the listener hears of the cutter's one note ---
    if here == "passing" && a > 0.0 {
        panel(px - 14.0, py - 14.0, pw + 28.0, ph + 40.0, a);
        // two semitones either way of the note itself
        for k in 0..5 {
            let y = py + ph * (0.1 + 0.2 * k.to_float());
            draw_line(px, y, px + pw, y, #{ color: [ink[0], ink[1], ink[2], if k == 2 { 0.34 * a } else { 0.14 * a }], layer: 5 });
            draw_text(px + 4.0, y - 14.0, ["+2", "+1", "its own note", "-1", "-2 semitones"][k], 10.5, #{ color: [ink[0], ink[1], ink[2], 0.6 * a], font: "monospace", layer: 6 });
        }
        let n = pass_hist.len();
        if n > 1 {
            let t0 = pass_hist[0][0];
            let span = max(pass_hist[n - 1][0] - t0, 14.4);
            for i in 1..n {
                let p0 = pass_hist[i - 1];
                let p1 = pass_hist[i];
                if p1[0] - p0[0] > 0.2 { continue; }
                let tint = if p1[2] > 0.0 { amber } else { ink };
                let y0 = py + ph * (0.5 - 0.2 * 12.0 * ln(p0[1]) / ln(2.0));
                let y1 = py + ph * (0.5 - 0.2 * 12.0 * ln(p1[1]) / ln(2.0));
                draw_line(px + (p0[0] - t0) / span * pw, y0, px + (p1[0] - t0) / span * pw, y1, #{ color: [tint[0], tint[1], tint[2], 0.95 * a], thickness: 2.0, layer: 6 });
            }
        }
        draw_text(px, py + ph + 8.0, "sound_heard_pitch, as the mixer plays it:  doppler: 0, then 1", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.65 * a], font: "monospace", layer: 6 });
    }

    // --- 12: two buses as the mixer measured them: the organ in its room, and the shore ---
    if here == "room" && a > 0.0 {
        panel(px - 14.0, py - 14.0, pw + 28.0, ph + 40.0, a);
        draw_line(px, py + ph, px + pw, py + ph, #{ color: [ink[0], ink[1], ink[2], 0.3 * a], layer: 5 });
        draw_text(px + pw - 4.0, py + 2.0, "0 dB", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.6 * a], font: "monospace", align: "right", layer: 6 });
        draw_text(px + pw - 4.0, py + ph - 14.0, "-60 dB", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.6 * a], font: "monospace", align: "right", layer: 6 });
        let n = room_hist.len();
        if n > 1 {
            let t0 = room_hist[0][0];
            let span = max(room_hist[n - 1][0] - t0, 13.2);
            // what was done, and when a clap comes back: every echo_time after it
            for m in room_marks {
                if m[0] < t0 { continue; }
                let x = px + (m[0] - t0) / span * pw;
                draw_line(x, py + 18.0, x, py + ph, #{ color: [ink[0], ink[1], ink[2], 0.28 * a], layer: 5 });
                draw_text(x + 3.0, py + if m[1] == "clap" || m[1] == "play_audio" { 4.0 } else { 18.0 }, m[1], 9.5, #{ color: [ink[0], ink[1], ink[2], 0.7 * a], font: "monospace", layer: 6 });
                if m[1] == "clap" {
                    for k in 1..4 {
                        let xe = x + num(rm.echo_time) * k.to_float() / span * pw;
                        if xe < px + pw { draw_line(xe, py + ph - 10.0, xe, py + ph, #{ color: [teal[0], teal[1], teal[2], 0.8 * a], thickness: 1.5, layer: 6 }); }
                    }
                }
            }
            for c in 0..2 {
                let tint = if c == 0 { violet } else { teal };
                for i in 1..n {
                    let p0 = room_hist[i - 1];
                    let p1 = room_hist[i];
                    draw_line(px + (p0[0] - t0) / span * pw, py + ph * (1.0 - bar_of(p0[c + 1])), px + (p1[0] - t0) / span * pw, py + ph * (1.0 - bar_of(p1[c + 1])),
                        #{ color: [tint[0], tint[1], tint[2], 0.95 * a], thickness: 2.0, layer: 6 });
                }
            }
        }
        draw_text(px, py + ph + 8.0, "bus_level:  music, in its room   shore, all echo (ticks: 1.3 s apart)", 10.5, #{ color: [ink[0], ink[1], ink[2], 0.65 * a], font: "monospace", layer: 6 });
    }

    // --- Labels on the exhibits ---
    if a > 0.0 {
        let labels = [];
        if here == "source" {
            labels = [["min_distance 2.5 m", 0.0, -0.3, 2.5 + 0.4], ["max_distance 16 m", 0.0, -0.3, 16.4]];
        } else if here == "rolloff" {
            // up close only: from 60 m the three are one point
            if len3(sub3(ex_world(tour, 1, 0.0, 1.95, 0.0), cam_p)) < 16.0 {
                for i in 0..3 { labels.push([`rolloff ${num(pl.rolloffs[i])}`, -1.5 + i.to_float() * 1.5, 2.45, 0.0]); }
            }
        } else if here == "carillon" {
            for i in 0..8 { labels.push([`${fmt3(bell_pitch[i])}`, -2.28 + i.to_float() * 0.65, 0.42, -0.2]); }
            labels.push(["pitch", -2.95, 0.42, -0.2]);
        } else if here == "loops" {
            labels = [["rain", -1.75, 2.2, -0.1], ["wind", -0.65, 2.2, -0.1], ["the queue", 1.45, 0.3, 0.45]];
        } else if here == "buses" {
            // each name under its own fader, wherever the builder stood it
            for b in bus_names { labels.push([b, get_position(get_entity(`buses_lamp_${b}`)).x, 0.12, -0.3]); }
        } else if here == "duck" {
            labels = [["signal", -0.8, 3.05, -0.2], ["music", 0.75, 2.4, -0.2]];
        } else if here == "triggers" {
            labels = [["knock", -2.2, 0.25, 0.5], ["plink", -1.15, 0.25, 0.5], ["thud", -0.1, 0.25, 0.5], ["on_enter, on_exit", 1.75, 1.45, -0.55], ["on_interact", 2.55, 1.62, 0.85]];
        } else if here == "clock" {
            labels = [["the mixer's clock", -2.2, 1.62, -0.35], ["the frames' sum", -2.2, 0.84, 0.25]];
        }
        if labels.len() > 0 && st.contains("slot") {
            let k = st.slot;
            for l in labels {
                let p = ex_world(tour, k, l[1], l[2], l[3]);
                draw_world_text(p[0], p[1], p[2], l[0], 12.5, #{ color: [ink[0], ink[1], ink[2], 0.95 * a], align: "center", shadow: shadow });
            }
        }
    }

    // --- What the listener is given: audio_level(), the main track's own meter ---
    {
        let bw = 190.0;
        let x = w - 34.0 - bw;
        let y = h - 78.0;
        for c in 0..2 {
            let yy = y + 14.0 * c.to_float();
            // -40 dB to 0 dB across the bar
            let k = clamp01((db_of(meter[c]) + 40.0) / 40.0);
            draw_text(x - 14.0, yy - 3.0, if c == 0 { "L" } else { "R" }, 10.5, #{ color: [ink[0], ink[1], ink[2], 0.75], font: "monospace", layer: 6, shadow: shadow });
            draw_rect(x, yy, bw, 8.0, #{ color: [ink[0], ink[1], ink[2], 0.14], layer: 5 });
            draw_rect(x, yy, bw * k, 8.0, #{ color: [amber[0], amber[1], amber[2], 0.92], layer: 6 });
        }
        draw_text(w - 34.0, y - 17.0, `at the listener: audio_level()  ·  ${heard_n} sounds playing`, 10.0, #{ color: [ink[0], ink[1], ink[2], 0.55], align: "right", layer: 6, shadow: shadow });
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
            draw_rect(x, 30.0, tick * k, 3.0, #{ color: [amber[0], amber[1], amber[2], 0.95], layer: 7 });
        }
    }
    let mode = if walking { "walking  ·  Tab returns to the tour" } else if auto_play { "autoplay  ·  P holds it" } else { "held  ·  P plays on" };
    draw_text(w - 34.0, 42.0, mode, 11.0, #{ color: [ink[0], ink[1], ink[2], 0.7], align: "right", layer: 6, shadow: shadow });

    if walking && prompt != "" {
        draw_text(w / 2.0, h * 0.62, prompt, 15.0, #{ color: [amber[0], amber[1], amber[2], 0.95], align: "center", layer: 6, shadow: shadow });
    }
    let keys = if walking { "WASD walk  ·  mouse look  ·  Space jump  ·  F rings the hand bell  ·  you are the listener  ·  Tab back" }
        else if here == "bench" { "Up, Down  key  ·  -, =  value  ·  Space play  ·  R reset  ·  Left, Right  stations  ·  H words" }
        else if here == "buses" { "Up, Down  bus  ·  -, =  its volume  ·  U your own music volume  ·  R reset  ·  Left, Right  stations" }
        else { "Left, Right  stations  ·  Space act  ·  R reset  ·  Tab walk  ·  P hold  ·  H words" };
    draw_text(w - 34.0, h - 30.0, keys, 11.0, #{ color: [ink[0], ink[1], ink[2], 0.65], align: "right", layer: 6, shadow: shadow });
}
