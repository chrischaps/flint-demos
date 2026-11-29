// A sieve tray's counter: a sensor box over the tray (is_sensor), so balls
// pass into it, and on_trigger_enter hears each one land. The director keeps
// the tallies.

let tray = "";

fn on_init() {
    // layers_count_red -> red
    tray = entity_name(self_entity()).sub_string(13);
}

fn on_trigger_enter(other) {
    fire_event_data("tray", #{ tray: tray, ball: entity_name(other) });
}

fn on_trigger_exit(other) {
    fire_event_data("tray_left", #{ tray: tray, ball: entity_name(other) });
}
