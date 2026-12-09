// A plate under a falling ball. The sound is not this script's: the plate's
// audio_trigger plays it (on_collision = "knock"). This only tells the
// director a ball landed, so the plate can light and the readout count.

let plate = "";

fn on_init() {
    // trig_plate_wood -> wood
    plate = entity_name(self_entity()).sub_string(11);
}

fn on_collision(other, contact) {
    if entity_name(other).starts_with("trig_ball") { fire_event_data("plate", #{ plate: plate, impulse: contact.impulse }); }
}
