// A chime bar of the glockenspiel. Each marble that lands on it starts a
// contact, and Flint calls on_collision with the marble: the bar rings its
// note there, and tells the director which bar, so the bar glows and the
// readout counts it. The contact says how hard (its impulse, N·s): a marble
// dropping onto a bar rings it out, one rolling on from the last bar barely.

let me = -1;
let bar = 0;

fn on_init() {
    me = self_entity();
    // chime_3 -> 3
    let n = entity_name(me);
    bar = n.sub_string(6).parse_int();
}

fn on_collision(other, contact) {
    if !entity_name(other).starts_with("marble") { return; }
    // a 50 g marble hits a bar at 0.016 to 0.061 N·s (tests/machine.rhai logs
    // the spread): a drop onto a bar near the top, a roll-on near the bottom
    let k = (contact.impulse - 0.01) / 0.05;
    let k = if k < 0.0 { 0.0 } else if k > 1.0 { 1.0 } else { k };
    let volume = 0.15 + 0.65 * k;
    play_sound_at(`chime_${bar}`, contact.x, contact.y, contact.z, #{ volume: volume, min_distance: 2.0, max_distance: 40.0 });
    fire_event_data("chime", #{ bar: bar, marble: entity_name(other), impulse: contact.impulse });
}
