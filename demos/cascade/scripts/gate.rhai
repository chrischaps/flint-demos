// The gate at the top of the lift: a sensor collider (is_sensor = true),
// so marbles pass through it, and on_trigger_enter hears each one. The
// director counts them: every marble through it has climbed the lift.

fn on_trigger_enter(other) {
    if entity_name(other).starts_with("marble") {
        fire_event_data("gate", #{ marble: other });
    }
}
