// The hand bell is an audio_trigger with on_interact (Flint#2072): whoever
// stands in its interactable's range and presses `interact` (F) rings it,
// with no script playing anything. The bell hangs under its exhibit's root,
// 23 m out on the ring, and is reached from where it is drawn (Flint#2099).
// This stands the walker 1.4 m from it and presses F twice
// (tests/handbell.playtest.txt): two bells start on the bells bus, the
// bell's own script hears on_interact both times, and audio_level(bell)
// reads them where they ring (Flint#2101).
//
//   flint playtest demos/soundings/soundings.scene.toml --frame-step 0.0333333 \
//     --input-script demos/soundings/tests/handbell.playtest.txt \
//     --expression-timeline demos/soundings/shots/timelines/13_triggers.timeline.json \n//     --test-script demos/soundings/tests/handbell.rhai --timeout 8

let heard = 0;
let stood = false;
let before = 0;
let loudest = 0.0;

fn on_event(name, data) { if name == "handbell" { heard += 1; } }

fn on_update() {
    let t = total_time();
    if !stood && t >= 1.0 {
        stood = true;
        let b = get_world_position(get_entity("trig_handbell"));
        let me = get_entity("walker");
        set_player(me);              // as the director does when a walk begins (Tab)
        let p = get_position(me);
        // toward the middle of the mole from the bell, on the deck
        let d = sqrt(b.x * b.x + b.z * b.z);
        set_position(me, b.x - b.x / d * 1.4, p.y, b.z - b.z / d * 1.4);
        before = sounds_started("bell");
        test_log("bell_at", [b.x, b.y, b.z]);
    }
    let m = audio_level(get_entity("trig_handbell"));
    if m.source_rms > loudest { loudest = m.source_rms; }
    if t < 6.0 { return; }
    let p = get_position(get_entity("walker"));
    let b = get_world_position(get_entity("trig_handbell"));
    test_log("stood_off_m", sqrt((p.x - b.x) * (p.x - b.x) + (p.y - b.y) * (p.y - b.y) + (p.z - b.z) * (p.z - b.z)));
    test_log("on_interact_heard", heard);
    test_log("bells_started", sounds_started("bell") - before);
    test_assert(heard == 2, "the hand bell's script heard on_interact twice");
    test_assert(sounds_started("bell") - before == 2, "and its audio_trigger started two bells, with no script playing them");
    test_log("loudest_source_rms", loudest);
    test_log("trigger_sounds_listed", playing_sounds(#{ kind: "trigger" }).len());
    test_assert(loudest > 0.1, `audio_level reads the trigger's bell where it rings: ${loudest}`);
    test_pass();
}
