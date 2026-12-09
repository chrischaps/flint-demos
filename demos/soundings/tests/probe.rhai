// A quick look at one station's sound: what the readers say each second.
let next = 0.0;
fn on_update() {
    let t = total_time();
    if t < next { return; }
    next = t + 1.0;
    let a = audio_level();
    let loops = playing_sounds(#{ looping: true });
    let names = [];
    for p in loops { names.push(`${p.name}/${p.group}`); }
    log(`probe t=${t} level L ${a.rms_left} R ${a.rms_right} playing ${sounds_playing()} loops ${names} music ${bus_level("music").rms} shore ${bus_level("shore").rms} world ${bus_level("world").rms} duck ${bus_duck_db("music")} bells_lp ${bus_lowpass("bells")}`);
}
