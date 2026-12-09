// The hand bell at the triggers' exhibit. Its sound is its audio_trigger's
// (on_interact = "bell"): this only tells the director it was rung, so the
// bell can light.

fn on_interact() {
    fire_event_data("handbell", #{});
}
