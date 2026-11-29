// A playtest's camera: `CAM=x,y,z,tx,ty,tz` is baked in by tools/look.sh
let sent = false;
fn on_update() {
    if !sent { sent = true; fire_event_data("debug_cam", #{ cam: CAMERA }); }
}
