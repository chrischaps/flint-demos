// The gate the pendulum swings through: a sensor. Its two sounds are its
// audio_trigger's (on_enter, on_exit); this only tells the director, so the
// gate can light and the readout count.

fn on_trigger_enter(other) {
    if entity_name(other) == "trig_bob" { fire_event_data("gate", #{ entered: true }); }
}

fn on_trigger_exit(other) {
    if entity_name(other) == "trig_bob" { fire_event_data("gate", #{ entered: false }); }
}
