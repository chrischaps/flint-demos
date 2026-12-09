# Soundings

A round stone mole in sea fog at blue hour. Nothing out there can be seen
from far off, so everything sounds: seven bell buoys ride the swell, a
lighthouse horn calls from 220 m away and comes back off the far shore, a
tender goes round with its engine running, a cutter runs past with its
whistle held, and in the middle a tide organ plays in a chamber of stone.
Round it, on a ring of plinths, eleven exhibits each show one thing the
audio package does.

A sound can't be photographed, so here **every sound is also a light, and
every meter is the mixer's own reading**. A lamp is as bright as its sound
is loud at that moment, and its colour is the mixer bus the sound plays on.
Every lamp, bar, fader, trace and decibel on screen is read back from the
mixer that frame. The camera is the listener: where a station stands is
where it hears from, and a test holds it to that.

Soundings is the package's showcase in three ways. It is a tour of what the
package can do. It is a source of stills and video for Flint's docs. And it
is a bench for trying the package's options and finding out what it can't do
yet.

```bash
flint play demos/soundings/soundings.scene.toml
```

Or in a browser, on WebGPU: [play.chaps.dev/play/?game=soundings](https://play.chaps.dev/play/?game=soundings).
There the mixer is the same kira in an AudioWorklet, and every lamp reads the
same levels: a sound's level at its source is worked out from its file on the
main thread, which has no audio frames of its own in a browser. The sounds
arrive a few seconds after the first frame, packed apart, so the first
bells are silent.

Wear headphones: half of it is left and right. The HUD is laid out in
points, for a screen about 1280 of them wide; in a bigger window at 100%
scaling add `--pixels-per-point 1.5` (for 1920 across) to keep it that size
(Flint#2113). It starts on autoplay,
fifteen stations of 16 s each, with the camera flying between them. Each
station has a few lines about what you're hearing and a live readout. Take
over whenever you like:

| Key | |
|---|---|
| Left, Right (or Q, E) | step through the stations |
| 1 to 9, 0 | the first ten stations (0 is the tenth) |
| P | hold autoplay, or play on |
| Space | this station's action: ring the next bell, queue three calls, step the rotor's pitch, call on the signal lamp, lower or lift the jar, clap, drop the balls, stall a frame, play at the bench |
| R | reset this station: the carillon back to rounds, the faders up, the balls and the pendulum back, the bench |
| at the desk and the bench: Up, Down / - and = | pick a bus or a key, change its value |
| U | at the desk: your own music volume (100%, 60%, 30%), which the player keeps between runs |
| Tab | walk the mole in first person (WASD, mouse, Space jumps, F rings the hand bell); Tab again returns to the tour. You are the listener: walk up to what you hear |
| H | hide the words |

`flint play … --debug-mode audio` (or F3's Audio panel) lays the engine's own
audio view over any of it: every source's two distances, each one-shot where
it played, the buses and the voices.

## The stations

| | Station | What it shows | What drives it |
|---|---|---|---|
| 1 | Steering by ear | the whole place: bells rung on seven buoys that ride the swell, the horn across the water and its echo, the organ, the tender | `play_sound_on(buoy, "bell", #{ max_same: 7 })`; the horn, an `audio_source` with `send = "shore"`; `audio_source`s started by `play_audio` |
| 2 | A sound has a place | one looping beacon and its two distances, drawn on the deck; past the far ring Flint pauses the loop and picks it up where it stopped | `audio_source` (`loop`, `spatial`, `min_distance`, `max_distance`) |
| 3 | How far it carries | three pingers, the same 4 m and 60 m, with rolloff 0.6, 1 and 2, heard from 5 m out to 61 m; the three curves plotted with the listener on them | three `audio_source`s, each with its own `rolloff`, struck with `play_audio` |
| 4 | Left and right | the tender crosses in front from left to right and goes round behind; a map from above, and each ear's level | an `audio_source` riding its entity; `bus_level("world")`'s left and right |
| 5 | Going past | a cutter runs by at 24 m/s with its whistle on one note, first with `doppler: 0`, then with `doppler: 1`: a semitone sharp coming, a semitone flat going, plotted as the rate the mixer plays it at | `play_sound_on(cutter, "whistle", #{ looping: true, doppler: 1 })`, `sound_heard_pitch(h)` |
| 6 | One sample, a whole scale | eight bells from one file, each sounding from its own place, rung in plain hunt (each row the last with neighbours swapped) | `play_sound_at("bell", x, y, z, #{ pitch, max_same: 12 })` |
| 7 | Loops, fades and a queue | rain and wind crossfaded, each column standing at the volume the mixer has it at; three calls, each started when the last has ended | `looping: true`, `set_sound_volume(h, v, fade)`, `sound_volume(h)`, `is_sound_playing`, `stop_sound_group` |
| 8 | Speed heard as pitch | a rotor's note glided between five pitches, the rotor turning as fast as the mixer says it sounds; the tender's engine following its throttle | `set_sound_pitch(h, pitch, fade)`, `sound_pitch(h)`; `audio_source.pitch` set live |
| 9 | A mixer in a table | seven buses, five of them the scene's own, as faders and as a tree with a meter each: weather alone, then world (which takes weather, bells and shore with it), then music; your own volume over the game's | `[audio.buses]` in the scene file, `audio_buses()`, `set_bus_volume(bus, v, fade)`, `bus_volume`, `bus_level`, `set_user_bus_volume` |
| 10 | Making room | a Morse call ("FLINT") on the signal bus, and the organ dropping 12 dB under it with no script fading anything; the dip plotted as the mixer reports it | a bus's `duck = { under, by_db, attack, release }`, `bus_duck_db("music")` |
| 11 | Something in between | a bell under a glass jar: the bells bus closed from 20 kHz to 500 Hz over 2.2 s as the jar comes down, the organ untouched; then the whole mix | `set_bus_lowpass(bus, hz, fade)`, `bus_lowpass`, `set_audio_lowpass(hz, fade)` |
| 12 | Stone, and the far shore | the organ's chamber turned up, then the organ stopped short so the stone rings on; a clap and the horn sent to a bus that is all echo, 1.3 s there and back | a bus's `reverb` and `echo`, `set_bus_reverb`, `send` and `send_volume`, `stop_audio(entity, fade)` |
| 13 | Sounds without a script | three plates that knock, plink and thud as hard as a ball lands on them, a gate a pendulum swings through, and a hand bell to walk up to and ring | `audio_trigger` (`on_collision` with `impulse_volume`, `pitch_spread`, `min_gap`, `max_same`; `on_enter`, `on_exit`; `on_interact`; `enabled`, `group`), `audio_level(entity)` |
| 14 | The sound's own clock | sixteen pads lit from the mixer's clock over sixteen lit from summed `delta_time`; one frame takes half a second and the sum stays behind | `audio_position(entity)`, `audio_output_latency()` |
| 15 | The bench | one sound with every option the play functions take, played where the lamp stands; the readout is the call as a script would write it, and the peak the mixer measured | `play_sound`, `play_sound_at`, `send`, `set_bus_lowpass`, `sound_level(h)` |

The stations are data. `tour.toml` holds each one's words, its camera and
its readout, where each loud thing is and how far it carries, and the
bench's keys, values and autoplay script. `scripts/soundings.rhai` reads it
with `load_data`. Edit the file and reload the scene to try another framing
or another range.

## What the lights and meters are

- **A lamp is its sound, where it is made.** Its light is `source_rms`,
  from `sound_level(handle)` for a sound a script played and
  `audio_level(entity)` for an `audio_source` or an `audio_trigger`: the
  mixer's own measure of the file at its playhead times its volume, over
  the last frame, before distance, ears and bus. So a buoy 150 m off is as
  bright as the one beside you, the bell under the jar stays lit while the
  low-pass takes its treble, and a plate glows as hard as its ball landed.
  The signal lamp is on while its call's level is up, which is the Morse.
- **Everything else on screen is the mixer's reading too**, asked for that
  frame: the two bars at the bottom right are `audio_level()`, the desk's
  meters `bus_level(bus)` over `bus_volume(bus)`, the organ's lantern
  `bus_level("music")`, the duck's trace `bus_duck_db("music")`, the jar's
  height `bus_lowpass("bells")`, the two columns and the rotor
  `sound_volume` and `sound_pitch` along their fades, the cutter's trace
  `sound_heard_pitch` (its pitch times the Doppler shift, as sent to the
  mixer), the room's two traces `bus_level` of `music` and `shore`, the
  bench's peak `sound_level`. The director runs no ramp of its own and
  keeps no sum: it asks the mixer for a fade and then draws what the mixer
  says.

The first build could do none of this (Flint#2068), and kept its own
account of what it had asked the mixer for. The second read the buses but
not the sources: its lamps followed `sounds.toml`, a table of each file's
loudness sixty times a second written by the tool that made the sounds,
and its Doppler trace was the formula. Both are gone (Flint#2101). The
table and the mixer agree, as they should: a bell's `source_rms` falls
along the table's curve within seven hundredths of its top. The passing
station now prints the formula beside the reading. For the first third of
a second of the pass the reading climbs to the formula's value; over the
388 frames after that, `sound_heard_pitch` and `c / (c - closing speed)`
differ by 0.0005 on average and 0.003 at most, and the mixer played the
whistle from 1.072 of its pitch coming to 0.937 going.

What is still worked out by the script says so on screen: the plotted
curves of stations 2, 3 and 11 are the package's formulas (what the falloff
and a low-pass do, not a measurement).

What you hear is all the mixer's: kira on the desktop, the worklet in a
browser.

## A test bed

- The bench is the quickest experiment: a sound, its volume, pitch, loop,
  bus, whether it has a place, how far off, `min_distance`, `max_distance`,
  `rolloff`, a send to the shore, and a low-pass on its bus. Space plays it,
  a lamp stands where it plays, and the readout gives the call, what the
  falloff makes of it, and the peak `sound_level` measured. On autoplay it
  plays a bell at 8 m, at 20 m (nearly gone at the default 25 m), again
  with `max_distance` 200, an octave down, then near again and sent to the
  shore.
- Walk mode (Tab) leaves every source of the world playing at its place, so
  you can walk up to the beacon until it is at full volume, out past its far
  ring until it stops, round the organ with the tender passing behind you,
  and up to the hand bell to ring it. The cutter goes by every 22 s.
- `tests/tour.rhai` plays the whole tour headless, every station once and
  the first again (272 s, 8,162 frames, 40 s to run). A playtest mixes on
  the game clock (Flint#2070), so it checks what is played: no loop
  outlives its station (`playing_sounds(#{ looping: true })`, every half
  second), no trigger's sound is playing outside the triggers' station
  (`playing_sounds(#{ kind: "trigger" })`, every frame) and no knock or
  thud has started before it, the horn reads at its source, the mixer plays
  the whistle between 1.05 and 1.08 of its pitch coming and 0.92 and 0.95
  going, the queue never has two calls at once, the music ducks 12.0 dB and comes
  back, the world bus fades to 0.12, the bells' low-pass closes to 500 Hz,
  the shore bus carries an echo, the mix never reaches full scale, every
  bus ends as it began, and the click track's clock and a sum of
  `delta_time` stay within 20 ms (they stayed within 15 microseconds):

  ```bash
  flint playtest demos/soundings/soundings.scene.toml --render --width 480 --height 270 \
    --frame-step 0.0333333 --test-script demos/soundings/tests/tour.rhai --timeout 280
  ```

- `tests/listener.rhai` holds the first promise, with a first-person
  player standing 11.5 m from the camera: `listener_position()` is the
  camera's (0.0 m off), a bell played at the camera is as loud as one with
  no place (3.7 dB under it, the centre of the pan), and one 12 m ahead is
  down by the falloff (26.2 dB; the formula says 27.5).
- `tests/handbell.rhai` stands the walker beside the hand bell and presses F
  twice (`tests/handbell.playtest.txt`): two bells start on the bells bus
  with no script playing them, and `audio_level(bell)` reads them.
- `tests/walk.rhai` walks: Tab, a quarter turn of the mouse, W for two
  seconds (6.80 m, all of it the way the mouse turned), a jump (1.32 m),
  Tab; the camera at the walker's eye and the listener on the camera. Each
  test's header has its command.
- `tests/probe.rhai` logs what the readers say once a second, for any
  station: add `--test-script demos/soundings/tests/probe.rhai` and an
  `--expression-timeline` from `shots/timelines/`.
- `tools/stations.py [T] [width] [stations]` renders every station at T
  seconds in, on one sheet (renders/soundings/), one headless
  `flint playtest --render --expression-timeline` run each.
  `tools/look.sh T "x,y,z,tx,ty,tz" out.png` renders one frame from any
  camera.
- Every run ends with the engine's own account, the `[sound]` lines: how
  many sounds started, the most at once, how many were past their max
  distance or stolen by the cap, and the count on each bus.

Things the bench and the build turned up, each checked against the engine:

- **Four placed one-shots of a sound, unless you say.** `play_sound_at`
  keeps four of one sound playing and fades the oldest out over 50 ms when
  a fifth starts. The carillon's lowest bell rings for 2.6 s and a stroke
  comes every 0.2 s, so it asks for `max_same: 12`. With 8 the run's
  `[sound]` line counted 5 stolen; with 12, none. A trigger asks the same
  way (`audio_trigger.max_same`, Flint#2102): the plates have 8, since a
  ball's bounces come faster than a plink ends.
- **A loop past its max distance is paused, not silent.** The beacon stops
  10% past its far ring and resumes inside 5%, from where it stopped. A
  one-shot started past its `max_distance` is never started at all, and the
  run's account says so ("1 past their max distance" was the bench's bell
  at 20 m, while the listener was still at the walker: see below).
- **A frame gets at most 0.25 s of `delta_time`.** The clock station's
  half-second frame (506 ms measured) left the summed clock 217 ms behind
  the mixer's on a live run. In a playtest or a take every frame is the same
  length and the mixer is on the same clock, so there the two rows can't
  part, and the station says so instead of faking it.
- **A duck needs no level.** The music dips while anything is playing on
  `signal`, at any volume, so the dip holds through the gaps in the Morse
  and lets go 0.8 s after the call's file ends. `bus_duck_db` reads -12.0
  at the bottom.
- **A trigger is switched on and off** (`audio_trigger.enabled`, read
  live, Flint#2102). The plates' and the gate's start off: the balls fall
  on their plates as the scene opens and the pendulum swings through its
  gate all the while, and nothing sounds until the tour arrives (or a
  walker comes within 9 m) and the director sets `enabled`. Before the
  field existed the balls were held in the air with `gravity_scale = 0`;
  before that, 43 knocks and tones played under the harbour.
- **With a first-person player in the scene, the listener is that player's
  eye unless you say.** The first build had the package's player for its
  walk mode, so its whole tour was heard from one spot near the middle of
  the mole, facing north: every station about as loud as every other, left
  and right fixed. Nothing could measure it then. `sound_level` could: a
  bell played at the camera's own position read 26.6 dB under one with no
  place. The second build walked a capsule of its own to have no eye in
  the scene. Now the walker is the package's player again and the director
  says `set_listener_to_camera(true)` once (Flint#2098): the ears are on
  the tour's camera at a station and on the walker's eye on a walk. The
  player waits with no speed, no jump and no mouse until Tab, when the
  director sets its `character_controller` from `tour.toml`'s `[walk]`.
- **An interactable is reached from where it is drawn** (Flint#2099). It
  used to be measured from its own transform, which for a child is its
  place under its parent, so a hand bell under its exhibit's root rang for
  nobody standing at it and had to stand in the world. It is a child of its
  exhibit like everything else there.
- **A loop plays until it is stopped.** The first build kept four station
  loops in their own variables and never stopped them, so from the sixth
  station on they played under everything, a copy more each lap. The
  playtest passed and a live run logged nothing; a listener found it. Now
  every sound a station starts carries `group: <station>`, leaving a
  station is one `stop_sound_group(station, 0.8)`, and two seconds later
  the director lists `playing_sounds(#{ looping: true })` and warns about
  any that isn't the new station's (Flint#2080). The tour test holds the
  same rule.
- **A dynamic body can simply be moved.** `set_position` then
  `set_velocity(0, 0, 0)` puts a ball back over its plate and the pendulum
  back on its arc, joint and all. The older way (kinematic, move, dynamic)
  threw the balls more than 20 m up: a kinematic body keeps the velocity of its last
  move when it turns dynamic.

## What it's made of

- `tools/sounds.py` writes `audio/` (twenty-two mono 16-bit WAVs, 2.5 MB).
  Every sample is computed with numpy from sines, noise
  and envelopes, so the files are the same every run and nothing is
  licensed from anywhere: a bell of inharmonic partials, a two-reed horn, a
  sea of filtered noise that closes on its own length, a click track, eight
  bars of A minor for the organ, Morse, a steam whistle, a clap.
- `tools/build_scene.py` writes `soundings.scene.toml` (419 entities). The
  plinths stand on a ring turned to face the middle, so the geometry is
  computed: edit the builder and run it again rather than editing the
  scene. Each exhibit is a root entity on its plinth with its parts as
  children, so its numbers are in its own frame. Everything is drawn by its
  `bounds`; there are no models.
- The mixer is in the scene file too: `[audio.buses]` declares `world` with
  `weather`, `bells` and `shore` (all echo) under it, and `signal`, and
  gives the engine's `music` bus a reverb and a duck. They are laid over
  the project's buses while the scene is loaded and gone when it isn't
  (Flint#2078), so nothing of Soundings is outside its folder.
- `scripts/soundings.rhai` is the director: the tour, every sound a script
  plays, every lamp, and the HUD with its plots. The HUD is drawn in
  points and anchored to the screen's edges. A take is laid out 1280 points
  wide whatever its pixels (the shot list's `points_wide`, Flint#2100), so
  the nine wrapper functions that used to scale all 112 draw calls are
  gone. A live window has no such setting yet (Flint#2113).
  `scripts/plate.rhai`, `gate.rhai` and `handbell.rhai` only tell it that a
  trigger fired (the trigger plays the sound).

The director sets the shadows to fit the mole (`set_quality`: 60 m, four
cascades of 4096). Fourteen point lights, of the sixteen a scene may have,
are lamps.

Measured live at 1080p with vsync on (release, RTX 4070), the whole tour
with `--mute`: 15,583 frames in 260 s, 59.9 fps, 199 draw calls a frame,
no script errors, no mixer warnings, nothing from the loop audit. One
hitch: the clock station's own stalled frame (509 ms). The engine's
account of the run: 289 sounds started, 13 at once at most, none past
their max distance, none stolen by the cap. **None of that is a listen.**
The first build measured as clean, had four loops playing under every
station and was heard from the wrong place; what a run can now check it
checks, and it still wants ears. The films have sound now, so a listen no
longer needs the engine: any `main.mp4` will do.

## Stills and video

```bash
flint capture demos/soundings/soundings.shots.toml --encode mp4   # captures/soundings/<shot>/main.mp4, main/frame_NNNN.png, sound.wav
bash demos/soundings/tools/stills.sh                              # renders/soundings/still_NN_<id>.png, stills.png
```

`soundings.shots.toml` lists the whole tour with its words (240 s) and each
station clean (no words, no flight in, 16 s). **The films have sound.** A
stepped run mixes on the film's own clock and keeps the mix (Flint#2067),
so each take is frames, a `sound.wav` beside them, and an mp4 with both;
the lamps and meters in the picture are readings of the mixer that made
the sound. The sixteen takes are 14,416 frames at 1920x1080 and 480 s of
sound, captured in a little over five minutes (release, RTX 4070), plus
the encode. Filmed twice with `--verify`, every take comes out the same: each
frame byte for byte, each sample of the sound.

A station take picks its station through an expression timeline
(`shots/timelines/NN_<id>.timeline.json`:
`{"station": N, "cut": true, "captions": false}`). Any run can do the same,
live and with sound.

## What it leans on

From the audio package: `audio_source` (looping, spatial and not, on game
buses, `rolloff`, `doppler`, `send`, `group`, its `volume` and `pitch` set live, started and
stopped with `play_audio` and `stop_audio`, culled out of earshot);
`audio_trigger` (`on_collision`, `on_enter`, `on_exit`, `on_interact`,
`impulse_volume`, `pitch_spread`, `min_gap`, `max_same`, `enabled`,
`group`, `volume`, `pitch`, `bus`, distances); `play_sound`, `play_sound_at` and `play_sound_on` with every
option (`volume`, `pitch`, `looping`, `bus`, `group`, `send`, `send_volume`,
`min_distance`, `max_distance`, `rolloff`, `doppler`, `max_same`);
`stop_sound`, `stop_sound_group`, `playing_sounds`, `set_sound_volume` and
`set_sound_pitch` with fades; `is_sound_playing`; the readers `audio_level`,
`bus_level`, `sound_level` (and both `audio_level(entity)` and
`sound_level`'s `source_rms`), `sound_heard_pitch`, `listener_position`,
`bus_volume`, `bus_lowpass`, `bus_duck_db`,
`sound_volume`, `sound_pitch`, `sound_position`, `sounds_playing`,
`sounds_started`, `audio_buses`; `audio_position`, `audio_output_latency`;
a scene's own buses with parents, a duck, a reverb and an echo;
`set_bus_volume`, `set_bus_lowpass`, `set_audio_lowpass`, `set_bus_reverb`,
each with a fade; `user_bus_volume` and `set_user_bus_volume`; `--mute`,
the Audio view and the `[sound]` account. Beyond it: the ocean
(`ocean_height`, `ocean_normal` float the buoys, the tender and the
cutter), physics (dynamic bodies, a hinge, a sensor),
the first-person package's player, `set_listener_to_camera`, `set_player`,
`interactable` and `find_nearest_interactable` for the walk, `bounds.shape`, `load_data`,
`draw_line_3d`,
`draw_world_text`, the script draw calls for every plot, expression
timelines, `flint playtest` and `flint capture`.

## Roadblocks

Building Soundings has filed twenty-one tickets against Flint. Nineteen are
fixed in the engine this repository carries. What each was, and what the
showcase does with the fix:

| | was | now |
|---|---|---|
| **Flint#2068** | A script couldn't read the mixer: no level, no getters. | Every meter, fader and trace reads it. The script's own account of the mix, and the engine maths copied to feed it, are deleted. |
| **Flint#2069** | `audio_source` had no `rolloff` and couldn't be started or stopped. | The pingers are three sources with a `rolloff` each; the organ, the tender, the beacon and the click track start and stop on cue instead of waiting at volume 0. |
| **Flint#2070** | A playtest had no mixer. | The tour test checks the queue, the duck, the fades, the echo, the clocks and that no loop outlives its station; the films are playtests. |
| **Flint#2071** | A capture wasn't silent, and there was no master volume. | `--mute` for a silent run; the director mutes nothing itself. |
| **Flint#2072** | `audio_trigger`: `on_interact` played nothing, every trigger was at volume 1.0, no volume, pitch, bus or distances. | A ball's last bounce is quieter than its first (`impulse_volume`), no two knocks are the same pitch (`pitch_spread`), and there is a hand bell to ring. |
| **Flint#2073** | The four-a-sound cap on placed one-shots was undocumented and fixed. | The carillon's bells each sound from their own place, with `max_same: 12`. |
| **Flint#2074** | `set_bus_volume`, `set_bus_lowpass` and `set_audio_lowpass` took no fade. | The desk and the jar ask for one fade and draw what the mixer reports of it. |
| **Flint#2075** | A script's placed sound couldn't move, and nothing had Doppler. | The buoys' bells ride the swell with them; station 5 is a cutter going past, with and without the shift. |
| **Flint#2076** | No audio view. | `--debug-mode audio`, and the `[sound]` account at the end of every run, which is how the carillon's stolen bells were found. |
| **Flint#2077** | No reverb or echo. | The organ has its chamber, the horn its far shore; station 12. |
| **Flint#2078** | A scene couldn't declare buses, and a script couldn't list them. | The buses are in the scene file and the desk draws its tree from `audio_buses()`. Nothing of the demo is in `flint.toml`. |
| **Flint#2079** | `audio_trigger` played a child entity's sound at its local position. | The plates and the gate are children of their exhibit again. |
| **Flint#2080** | A dropped loop handle played for good; nothing listed what was playing. | Every sound has its station's `group`; leaving is one `stop_sound_group`; the audit and the test read `playing_sounds`. |
| **Flint#2067** | A filmed take had no sound, and a capture's mixer wasn't on the film's clock. | The films are `flint capture`'s, each with its `sound.wav` and the sound in its mp4. `tools/film.py`, which filmed silent playtests, is deleted. |
| **Flint#2098** | A script's camera didn't move the listener while the scene had a first-person player. | `set_listener_to_camera(true)`, once. The walker is the package's player again; the scripted capsule and its walking code are deleted. |
| **Flint#2099** | An interactable under a parent was in reach only from its local position. | The hand bell is a child of its exhibit. |
| **Flint#2100** | `flint playtest --render` had no pixels-per-point, so the director scaled every HUD draw call itself. | The shot list says `points_wide = 1280`; the nine scale wrappers and their 112 call sites are plain draw calls. |
| **Flint#2101** | No reader for a source's or a trigger's sound, for a level at the source, or for the pitch Doppler makes. | Every lamp is `source_rms` from the mixer and the cutter's trace is `sound_heard_pitch`. `sounds.toml` and the formula's trace are deleted. |
| **Flint#2102** | `audio_source` and `audio_trigger` took no `send`, `group` or (a trigger) `max_same`, and a trigger couldn't be switched off. | The horn is an `audio_source` with `send = "shore"`; the plates have `max_same = 8`; the triggers are off until their station and stop with it. |

Still open, found on this pass:

| | |
|---|---|
| **Flint#2113** | A game can't say how wide its HUD is laid out for a live window: `--points-wide` is playtest's and capture's only. In a window the HUD is in the display's points; pass `--pixels-per-point` to size it. |
| **Flint#2182** | A scene packed alone (play.chaps.dev's way) leaves out a sound named without its extension, as the play calls and the triggers here name theirs, so it played 7 of its 22 sounds in the browser. `scripts/soundings.rhai` lists all 22 files as whole paths (`PACKED_SOUNDS`), which nothing reads, so the pack finds them. Take that list out once #2182 is fixed. |
