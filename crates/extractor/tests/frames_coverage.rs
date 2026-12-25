//! Coverage must be temporal even when every frame is visually identical.
#![allow(clippy::unwrap_used)]
#[path = "frames_states/fixture.rs"]
mod fixture;
use std::process::Command;

#[test]
fn coverage_spans_the_timeline_and_preserves_irregular_source_pts() {
    let dir = fixture::scratch("coverage");
    let media = dir.join("screen.mkv");
    let out = dir.join("frames");
    let source = "color=black:s=320x180:r=25:d=8,select='eq(n,0)+eq(mod(n,25),6)+eq(mod(n,25),19)+eq(n,199)'";
    assert!(Command::new("ffmpeg")
        .args([
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            source,
            "-fps_mode",
            "passthrough",
            "-c:v",
            "ffv1"
        ])
        .arg(&media)
        .status()
        .unwrap()
        .success());
    let output = Command::new(env!("CARGO_BIN_EXE_vts-extract"))
        .arg("coverage")
        .arg(&media)
        .arg("--out")
        .arg(&out)
        .args(["--width", "256"])
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    let frames: Vec<serde_json::Value> = serde_json::from_slice(&output.stdout).unwrap();
    assert_eq!(frames.len(), 8);
    for (i, f) in (0..8).zip(&frames) {
        let t = f["timestamp_secs"].as_f64().unwrap();
        let pts = f64::from(i);
        assert!([pts + 0.24, pts + 0.76, 0.0, 7.96]
            .iter()
            .any(|&v| (t - v).abs() < 1e-5));
        assert!((pts..pts + 1.0).contains(&t));
        assert!(out.join(f["path"].as_str().unwrap()).is_file());
        assert!(f.get("scroll").is_none());
    }
    let dimensions = Command::new("ffprobe")
        .args([
            "-v",
            "error",
            "-show_entries",
            "stream=width",
            "-of",
            "csv=p=0",
        ])
        .arg(out.join("frame-001.jpg"))
        .output()
        .unwrap();
    assert_eq!(String::from_utf8(dimensions.stdout).unwrap().trim(), "256");
    assert!(frames[0]["timestamp_secs"].as_f64().unwrap() <= 0.24);
    assert!(frames[7]["timestamp_secs"].as_f64().unwrap() >= 7.76);
}
