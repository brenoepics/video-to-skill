//! Irregular source times cannot be reconstructed from the sample ordinal.
#![allow(clippy::unwrap_used)]
#[path = "frames_states/fixture.rs"]
mod fixture;

use fixture::{scratch, toolchain};
use std::process::Command;
use vts_extract::frames::settled;

#[test]
fn settled_images_and_pts_follow_irregular_source_times() {
    let dir = scratch("settled-vfr");
    let media = dir.join("input.mkv");
    // Frames at 0, 40, 160, 520 and 920 ms. The 40 ms frame shares the
    // first time bin. The transition to white is at 520 ms.
    let source = "color=black:s=320x180:r=25:d=1,\
        drawbox=w=iw:h=ih:t=fill:c=white:enable='gte(n,13)',\
        select='eq(n,0)+eq(n,1)+eq(n,4)+eq(n,13)+eq(n,23)'";
    let status = Command::new("ffmpeg")
        .args(["-v", "error", "-f", "lavfi", "-i", source])
        .args(["-fps_mode", "passthrough", "-c:v", "ffv1"])
        .arg(&media)
        .status()
        .unwrap();
    assert!(status.success());
    let out = settled::save_sidecar(&toolchain(), &media, &dir).unwrap();
    let manifest: serde_json::Value =
        serde_json::from_slice(&std::fs::read(out.join("frames.json")).unwrap()).unwrap();
    assert_eq!(
        manifest,
        serde_json::json!([
            {"timestamp_secs":0.16,"path":"frame-001.jpg"},
            {"timestamp_secs":0.92,"path":"frame-002.jpg"}
        ])
    );
    for (file, expected) in [("frame-001.jpg", 0), ("frame-002.jpg", 255)] {
        let pixel = Command::new("ffmpeg")
            .args(["-v", "error", "-i"])
            .arg(out.join(file))
            .args(["-vf", "scale=1:1,format=gray", "-f", "rawvideo", "-"])
            .output()
            .unwrap();
        assert!(pixel.status.success());
        assert_eq!(pixel.stdout.len(), 1);
        assert!(pixel.stdout[0].abs_diff(expected) <= 3);
    }
    let output = Command::new(env!("CARGO_BIN_EXE_vts-extract"))
        .arg("settled")
        .arg(media)
        .arg("--after-change")
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    assert_eq!(
        serde_json::from_slice::<serde_json::Value>(&output.stdout).unwrap(),
        serde_json::json!([{"timestamp_secs":0.52},{"timestamp_secs":0.92}])
    );
}
