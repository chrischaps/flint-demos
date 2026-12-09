// The whole tour plays itself: 272 s of autoplay, every station once and the
// first again, with no script error. A playtest mixes on the game clock
// (Flint#2070), so this checks what is played, not only what it hangs on:
//
//   - no loop outlives its station: every looping sound playing_sounds lists
//     belongs to the station the tour is at (or the one it left 2 s ago)
//   - the plates and the gate sound at the triggers' station and nowhere
//     else: their audio_triggers are switched off until then (enabled,
//     Flint#2102), so this listens for them (playing_sounds' kind: "trigger",
//     Flint#2101) rather than counting collisions, which go on regardless
//   - the queue never has two calls sounding at once
//   - the music ducks 12 dB under a call, and comes back
//   - a bus fades down and back, the bells' low-pass closes to 500 Hz, the
//     shore bus carries an echo, and every bus ends where it began
//   - the click track's own clock and a sum of delta_time stay together,
//     since nothing here stalls
//
//   flint playtest demos/soundings/soundings.scene.toml --render --width 480 --height 270 \
//     --frame-step 0.0333333 --test-script demos/soundings/tests/tour.rhai --timeout 280

let ids = ["soundings", "source", "rolloff", "ears", "passing", "carillon", "loops", "pitch", "buses", "duck",
           "lowpass", "room", "triggers", "clock", "bench"];
let hold = 16.0;

let plates = #{ wood: 0, glass: 0, drum: 0 };
let entered = 0;
let left = 0;
let stray = 0;                // frames a trigger's sound was playing outside its station
let stray_names = [];
let knocks_before = -1;       // knocks and thuds started before their station (the desk plays plinks of its own)
let horn_lit = 0.0;           // the horn where it is made: audio_level(lighthouse_horn).source_rms
let heard_fast = 1.0;         // the cutter's whistle as the mixer plays it: sound_heard_pitch
let heard_slow = 1.0;
let far = 0.0;
let next_look = 0.5;
let stray_loops = [];         // "name/group at t" for each loop found where it shouldn't be
let most_calls = 0;
let deepest_duck = 0.0;
let duck_after = -100.0;
let lowest_world = 1.0;
let lowest_cut = 20000.0;
let loudest_shore = 0.0;
let loudest_mix = 0.0;
let most_at_once = 0;
let clock_sum = -1.0;
let clock_worst = 0.0;

fn on_event(name, data) {
    // The triggers' station is the thirteenth: 192 s to 208 s. These are the
    // plates' and the gate's own scripts, which hear every collision; the
    // count is of the station's.
    let t = total_time();
    if t < 192.0 || t > 208.5 { return; }
    if name == "plate" { plates[data.plate] += 1; }
    if name == "gate" { if data.entered { entered += 1; } else { left += 1; } }
}

fn on_update() {
    let t = total_time();
    let dt = delta_time();
    let at = (t / hold).floor().to_int() % ids.len();
    let into = t - (t / hold).floor() * hold;
    let here = ids[at];
    // the camera goes round: the furthest it gets from where it started
    let p = get_camera_position();
    let d = sqrt(p.x * p.x + (p.z - 30.0) * (p.z - 30.0));
    if d > far { far = d; }

    // a trigger's sound heard under any other station (2 s of grace for a tail fading out)
    if t < 192.0 || t > 210.5 {
        for s in playing_sounds(#{ kind: "trigger" }) {
            stray += 1;
            if stray_names.len() < 6 { stray_names.push(`${s.name} at ${t.round()} s`); }
        }
    }
    if here == "triggers" && knocks_before < 0 { knocks_before = sounds_started("knock") + sounds_started("thud"); }
    let hl = audio_level(get_entity("lighthouse_horn")).source_rms;
    if hl > horn_lit { horn_lit = hl; }
    if here == "passing" {
        for s in playing_sounds(#{ name: "whistle" }) {
            let hp = sound_heard_pitch(s.handle);
            if hp > heard_fast { heard_fast = hp; }
            if hp > 0.0 && hp < heard_slow { heard_slow = hp; }
        }
    }

    let mix = audio_level().peak;
    if mix > loudest_mix { loudest_mix = mix; }
    let n = sounds_playing();
    if n > most_at_once { most_at_once = n; }

    if here == "loops" {
        let calls = sounds_playing("signal");
        if calls > most_calls { most_calls = calls; }
    }
    if here == "duck" {
        let db = bus_duck_db("music");
        if db < deepest_duck { deepest_duck = db; }
    }
    if here == "lowpass" && into > 1.0 && duck_after == -100.0 { duck_after = bus_duck_db("music"); }
    if here == "buses" { let v = bus_volume("world"); if v < lowest_world { lowest_world = v; } }
    if here == "lowpass" { let hz = bus_lowpass("bells"); if hz > 0.0 && hz < lowest_cut { lowest_cut = hz; } }
    if here == "room" { let s = bus_level("shore").peak; if s > loudest_shore { loudest_shore = s; } }
    if here == "clock" && t < 230.0 {
        // the click track loops every 2 s: how far a plain sum of delta_time gets from it
        let pos = audio_position(get_entity("clock_source"));
        if pos >= 0.0 {
            if clock_sum < 0.0 { if into > 1.5 { clock_sum = pos; } }
            else {
                clock_sum += dt;
                let off = abs(((clock_sum - pos + 1.0) % 2.0) - 1.0);
                if off > clock_worst { clock_worst = off; }
            }
        }
    }

    if t >= next_look {
        next_look = t + 0.5;
        // A loop is its station's: by 2 s into a station, nothing looping is anyone else's
        let before = ids[(at + ids.len() - 1) % ids.len()];
        for s in playing_sounds(#{ looping: true }) {
            let ok = s.group == here || (into < 2.0 && s.group == before);
            if !ok && stray_loops.len() < 12 { stray_loops.push(`${s.name}/${s.group} at ${t.round()} s, station ${here}`); }
        }
    }

    if t < 272.0 { return; }
    test_log("knock", plates.wood);
    test_log("plink", plates.glass);
    test_log("thud", plates.drum);
    test_log("gate_entered", entered);
    test_log("gate_left", left);
    test_log("camera_far", far);
    test_log("stray_trigger_frames", stray);
    test_log("stray_trigger_names", stray_names);
    test_log("trigger_sounds_before_their_station", knocks_before);
    test_log("horn_source_rms", horn_lit);
    test_log("whistle_heard_fastest", heard_fast);
    test_log("whistle_heard_slowest", heard_slow);
    test_log("stray_loops", stray_loops);
    test_log("most_calls_at_once", most_calls);
    test_log("deepest_duck_db", deepest_duck);
    test_log("duck_after_db", duck_after);
    test_log("lowest_world_volume", lowest_world);
    test_log("lowest_bells_cutoff", lowest_cut);
    test_log("loudest_shore_peak", loudest_shore);
    test_log("loudest_mix_peak", loudest_mix);
    test_log("most_sounds_at_once", most_at_once);
    test_log("clock_worst_offset_s", clock_worst);
    test_log("bells_started", sounds_started("bell"));
    test_log("pings_started", sounds_started("ping"));
    test_log("whistles_started", sounds_started("whistle"));
    test_log("knocks_started", sounds_started("knock"));
    test_log("claps_started", sounds_started("clap"));
    test_log("horns_started", sounds_started("horn"));
    test_assert(plates.wood >= 3 && plates.glass >= 3 && plates.drum >= 3, "every plate struck at least three times");
    test_assert(entered >= 4 && left >= 4, "the pendulum through its gate at least four times each way");
    test_assert(far > 40.0, "the tour went round the mole");
    test_assert(stray == 0, `no trigger's sound was playing outside the triggers' station: ${stray_names}`);
    test_assert(knocks_before == 0, `the balls' first fall, with the triggers off, started no knock or thud: ${knocks_before}`);
    test_assert(horn_lit > 0.3, `the horn is an audio_source and reads where it is made: ${horn_lit}`);
    // 24 m/s past a listener standing still: c / (c - v) is 1.075 closing and 0.935 parting at most
    test_assert(heard_fast > 1.05 && heard_fast < 1.08, `the mixer played the whistle up to ${heard_fast} of its pitch coming`);
    test_assert(heard_slow < 0.95 && heard_slow > 0.92, `and down to ${heard_slow} going`);
    test_assert(stray_loops.len() == 0, `no loop outlived its station: ${stray_loops}`);
    test_assert(most_calls == 1, "the queue played its calls one at a time");
    test_assert(deepest_duck < -11.5 && deepest_duck > -12.5, "the music ducked 12 dB under the signal lamp's call");
    test_assert(duck_after > -0.1, "and came back once the call ended");
    test_assert(lowest_world < 0.13, "the world bus faded down to 0.12");
    test_assert(lowest_cut < 510.0, "the bells' low-pass closed to 500 Hz");
    test_assert(loudest_shore > 0.01, "the shore bus carried an echo");
    test_assert(loudest_mix < 1.0, "the mix never reached full scale");
    test_assert(clock_worst < 0.02, "the click track's clock and a sum of delta_time stayed within 20 ms");
    test_assert(sounds_started("whistle") == 2, "the cutter went by twice, once without Doppler and once with");
    test_assert(sounds_started("ping") >= 15, "the three pingers were played by play_audio");
    test_assert(sounds_started("knock") >= 3, "the knock plate's trigger played");
    for b in ["sfx", "music", "world", "weather", "bells", "shore", "signal"] {
        test_assert(bus_volume(b) == 1.0 && bus_lowpass(b) >= 19999.0, `the ${b} bus ended as it began`);
    }
    test_pass();
}
