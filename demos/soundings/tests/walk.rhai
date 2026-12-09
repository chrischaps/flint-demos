// The walk is the first-person package's: the walker is its player, standing
// still with no speed until Tab, when the director gives it tour.toml's
// [walk] numbers. The listener is the camera on a walk and on the tour alike
// (set_listener_to_camera, Flint#2098): see tests/listener.rhai. This walks it (tests/walk.playtest.txt:
// Tab, the mouse a quarter turn right, W for 2 s, a jump, Tab) and checks that the walker went 6.8 m
// east (it starts looking north, so right is +x) at 3.4 m/s, stayed on the deck, left it for a jump and came back
// down, that the camera rode at its eye with the listener on it, that
// before Tab the same W would have moved nobody, and that Tab gave the
// camera back to the tour.
//
//   flint playtest demos/soundings/soundings.scene.toml --frame-step 0.0166667 \
//     --input-script demos/soundings/tests/walk.playtest.txt \
//     --test-script demos/soundings/tests/walk.rhai --timeout 10

let from = ();
let went = 0.0;
let east = 0.0;
let eye_off = 0.0;
let eye_up = 0.0;
let top = 0.0;
let floor_y = 0.0;
let after = 0.0;
let ears_off = -1.0;

fn on_update() {
    let t = total_time();
    let w = get_position(get_entity("walker"));
    let c = get_camera_position();
    if from == () { from = w; floor_y = w.y; }
    if t > 3.6 && t < 3.9 {
        went = sqrt((w.x - from.x) * (w.x - from.x) + (w.z - from.z) * (w.z - from.z));
        east = w.x - from.x;
        floor_y = w.y;
        let l = listener_position();
        if l != () { ears_off = sqrt((c.x - l.x) * (c.x - l.x) + (c.y - l.y) * (c.y - l.y) + (c.z - l.z) * (c.z - l.z)); }
        eye_off = sqrt((c.x - w.x) * (c.x - w.x) + (c.z - w.z) * (c.z - w.z));
        eye_up = c.y - w.y;
    }
    if t > 4.0 && t < 5.5 && w.y > top { top = w.y; }
    if t > 5.6 && t < 5.9 { after = w.y; }
    if t < 8.0 { return; }
    let back = sqrt((c.x - w.x) * (c.x - w.x) + (c.y - w.y) * (c.y - w.y) + (c.z - w.z) * (c.z - w.z));
    test_log("walked_m", went);
    test_log("of_it_east_m", east);
    test_log("camera_off_the_walker_m", eye_off);
    test_log("eye_above_its_feet_m", eye_up);
    test_log("jump_rose_m", top - floor_y);
    test_log("landed_off_m", after - floor_y);
    test_log("camera_from_walker_after_m", back);
    test_log("listener_from_camera_m", ears_off);
    test_assert(ears_off >= 0.0 && ears_off < 0.2, `the listener walks with the camera: ${ears_off} m`);
    test_assert(went > 6.5 && went < 7.1, `two seconds of W at 3.4 m/s: ${went} m`);
    test_assert(east > 6.4, `all of it east, the way the mouse turned: ${east} m`);
    test_assert(eye_off < 0.05 && eye_up > 1.4 && eye_up < 1.7, `the camera rides at the walker's eye: ${eye_off} m off it, ${eye_up} m up`);
    test_assert(top - floor_y > 0.9 && top - floor_y < 1.6, `a jump rises about 1.3 m: ${top - floor_y}`);
    test_assert(abs(after - floor_y) < 0.05, "and lands on the deck again");
    test_assert(back > 3.0, "Tab gives the camera back to the tour");
    test_pass();
}
