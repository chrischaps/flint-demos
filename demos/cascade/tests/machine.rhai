// The machine keeps going: in two minutes every marble is still in it and
// they have been round the lift and over the chimes again and again.
//
//   flint playtest demos/cascade/cascade.scene.toml --render --width 320 --height 180 \
//     --test-script demos/cascade/tests/machine.rhai --timeout 130
//
// --render is needed: the helix's and the return's colliders are procgen
// triangles, which a headless playtest without it never makes (the tracks
// would be boxes and every marble would fall).

let laps = 0;
let chimes = 0;
let hits = [];

fn on_event(name, data) {
    if name == "gate" { laps += 1; }
    if name == "chime" { chimes += 1; hits.push(data.impulse); }
}

fn on_update() {
    if total_time() < 120.0 { return; }
    let lost = 0;
    for k in 0..22 {
        let n = if k < 10 { `marble_0${k}` } else { `marble_${k}` };
        if get_position(get_entity(n)).y < 0.6 { lost += 1; }
    }
    test_log("laps", laps);
    test_log("chimes", chimes);
    test_log("lost", lost);
    hits.sort();
    let n = hits.len();
    if n > 0 {
        test_log("impulse_p10", hits[n / 10]);
        test_log("impulse_median", hits[n / 2]);
        test_log("impulse_p90", hits[n * 9 / 10]);
        test_log("impulse_max", hits[n - 1]);
    }
    test_assert(lost == 0, "no marble has left the machine");
    test_assert(laps >= 40, "at least 40 laps through the gate");
    test_assert(chimes >= 250, "at least 250 chimes rung");
    if lost == 0 && laps >= 40 && chimes >= 250 { test_pass(); } else { test_fail("the machine stalled"); }
}
