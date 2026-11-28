// Relief walk check, for `flint playtest` (see walk.input.txt): the player
// is measured against the ground every frame once the walk starts. Standing,
// the gap is the capsule's half height, about 1 m; sprinting off a crest it
// grows for a moment, and below 0 the player would be inside the hill.
let start = ();
let min_gap = 999.0;
let max_gap = -999.0;
let moved = 0.0;
let climbed = 0.0;
let low = 999.0;
let high = -999.0;

fn on_update() {
    if total_time() < 5.1 { return; }
    let p = get_position(get_entity("player"));
    let gap = p.y - terrain_height(p.x, p.z);
    if start == () { start = p; }
    if gap < min_gap { min_gap = gap; }
    if gap > max_gap { max_gap = gap; }
    if p.y < low { low = p.y; }
    if p.y > high { high = p.y; }
    let dx = p.x - start.x;
    let dz = p.z - start.z;
    let d = sqrt(dx * dx + dz * dz);
    if d > moved { moved = d; }
    test_log("gap", gap);
    test_log("min_gap", min_gap);
    test_log("max_gap", max_gap);
    test_log("moved", moved);
    test_log("height_range", high - low);
}
