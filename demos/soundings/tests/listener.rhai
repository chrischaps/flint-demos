// The camera is the listener: Soundings' first promise, and one its first
// build broke without knowing. A scene with a first-person player keeps the
// listener at that player's eye whatever a script does with the camera, so
// the whole tour was heard from where the walker stood. The walker is that
// player again, and the director's one line, set_listener_to_camera(true)
// (Flint#2098), is what this holds it to; sound_level measures it (Flint#2068).
//
// At a station whose camera stands 11 m from the walker, this asks where the
// listener is (listener_position), plays one bell with no place, one at the
// camera, and one 12 m ahead of it, and reads what the mixer made of each. The bell at the camera must be about as loud
// as the one with no place (a placed sound is 3 dB down in each ear when it
// is dead centre), and the one ahead down by the package's falloff:
// -60 dB x ((12 - 1) / (25 - 1)) ^ 1 = -27.5 dB.
//
//   flint playtest demos/soundings/soundings.scene.toml --frame-step 0.0333333 \
//     --expression-timeline demos/soundings/shots/timelines/14_clock.timeline.json \
//     --test-script demos/soundings/tests/listener.rhai --timeout 6

let heard = [];
let begun = false;
let ears_off = -1.0;

fn db(a) { if a > 0.0 { 20.0 * ln(a) / ln(10.0) } else { -200.0 } }

fn on_update() {
    let t = total_time();
    if !begun && t > 1.0 {
        begun = true;
        let c = get_camera_position();
        let d = get_camera_direction();
        let n = sqrt(d.x * d.x + d.z * d.z);
        let w = get_position(get_entity("walker"));
        test_log("camera_to_walker_m", sqrt((c.x - w.x) * (c.x - w.x) + (c.y - w.y) * (c.y - w.y) + (c.z - w.z) * (c.z - w.z)));
        let o = #{ volume: 0.8, min_distance: 1.0, max_distance: 25.0, rolloff: 1.0, max_same: 8 };
        heard.push(#{ h: play_sound("bell", #{ volume: 0.8 }), peak: 0.0 });
        heard.push(#{ h: play_sound_at("bell", c.x, c.y, c.z, o), peak: 0.0 });
        heard.push(#{ h: play_sound_at("bell", c.x + d.x / n * 12.0, c.y, c.z + d.z / n * 12.0, o), peak: 0.0 });
    }
    if begun && t > 2.0 && ears_off < 0.0 {
        // as the frame began, the ears were where the frame is drawn from
        let c = get_camera_position();
        let l = listener_position();
        if l != () { ears_off = sqrt((c.x - l.x) * (c.x - l.x) + (c.y - l.y) * (c.y - l.y) + (c.z - l.z) * (c.z - l.z)); }
    }
    for i in 0..heard.len() {
        let m = sound_level(heard[i].h);
        if m.peak > heard[i].peak { heard[i].peak = m.peak; }
    }
    if !begun || t < 3.0 { return; }
    let flat = db(heard[0].peak);
    let here = db(heard[1].peak) - flat;
    let ahead = db(heard[2].peak) - flat;
    test_log("unplaced_db", flat);
    test_log("at_the_camera_db_under_it", here);
    test_log("12_m_ahead_db_under_it", ahead);
    test_log("listener_from_camera_m", ears_off);
    test_assert(ears_off >= 0.0 && ears_off < 0.6, `listener_position is the camera's, not the walker's 11 m off: ${ears_off} m`);
    test_assert(here > -4.0, `a bell at the camera is heard at the camera: ${here} dB under one with no place`);
    test_assert(ahead - here < -26.0 && ahead - here > -29.0, `12 m ahead it is 27.5 dB down by the falloff: ${ahead - here} dB`);
    test_pass();
}
