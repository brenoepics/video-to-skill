//! Small text edits on short clips can fit below the state threshold.
//! Draw glyph strokes with `FFmpeg` so tests need neither a font nor OCR.
#![allow(clippy::unwrap_used)]

#[path = "frames_states/fixture.rs"]
mod fixture;

use fixture::{scratch, toolchain};
use std::process::Command;
use vts_extract::bundle::ingest;
use vts_extract::frames::{extract_frame_track, FrameConfig};

fn times(name: &str, source: &str) -> Vec<f64> {
    let dir = scratch(name);
    let video = dir.join("input.mp4");
    let bundle = dir.join("bundle");
    let output = Command::new("ffmpeg")
        .args(["-v", "error", "-f", "lavfi", "-i", source, "-c:v", "mpeg4"])
        .arg(&video)
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    ingest(&video, &bundle, &toolchain()).unwrap();
    let track = extract_frame_track(&bundle, &toolchain(), &FrameConfig::default()).unwrap();
    let mut timestamps = Vec::new();
    for shot in track.shots {
        timestamps.push(shot.keyframe.timestamp_secs);
        for frame in shot.interior_keyframes {
            assert!(bundle.join(&frame.path).is_file());
            assert!((shot.start_secs..shot.end_secs).contains(&frame.timestamp_secs));
            timestamps.push(frame.timestamp_secs);
        }
    }
    timestamps.sort_by(f64::total_cmp);
    timestamps
}

#[test]
fn late_edits_expose_both_an_intermediate_and_the_final_state() {
    let source = "color=c=black:s=320x180:r=5:d=10,\
        drawbox=x=10:y=80:w=32:h=20:c=white:t=fill,\
        drawbox=x=50:y=80:w=10:h=20:c=white:t=2:enable='gte(t,6)',\
        drawbox=x=64:y=80:w=10:h=20:c=white:t=2:enable='gte(t,8)'";
    assert_eq!(times("late-edits", source), [0.0, 6.0, 8.0]);
}

#[test]
fn a_brief_edit_survives_before_the_settled_evidence() {
    let source = "color=c=black:s=320x180:r=5:d=9,\
        drawbox=x=10:y=80:w=100:h=20:c=white:t=2:enable='lt(t,2)',\
        drawbox=x=10:y=80:w=64:h=20:c=white:t=2:enable='between(t,2,2.9)',\
        drawbox=x=10:y=80:w=32:h=20:c=white:t=2:enable='gte(t,3)'";
    assert_eq!(times("brief-edit", source), [0.0, 2.0, 3.0]);
}

#[test]
fn a_blink_and_a_near_duplicate_do_not_fill_the_budget() {
    let source = "color=c=black:s=320x180:r=5:d=6,\
        drawbox=x=10:y=80:w=32:h=20:c=white:t=2,\
        drawbox=x=10:y=80:w=32:h=20:c=0xfafafa:t=2:enable='gte(t,2)',\
        drawbox=x=50:y=80:w=2:h=8:c=white:t=fill:enable='between(t,3,3.9)'";
    assert_eq!(times("blink", source), [0.0]);
}

#[test]
fn a_slow_scroll_alone_adds_no_evidence() {
    use std::fmt::Write;
    let mut source = String::from("color=c=black:s=320x228:r=5:d=7");
    for row in 0..19 {
        let y = row * 12;
        let width = 60 + (row * 37) % 200;
        write!(source, ",drawbox=x=10:y={y}:w={width}:h=6:c=white:t=fill").unwrap();
    }
    let delayed = format!("{source},crop=320:180:0:'12*floor(t/2)'");
    assert_eq!(times("scroll-only", &delayed), [0.0]);
    // Movement on the first transition leaves the settled main frame
    // after the opening sample. Neither side warrants an extra frame.
    source.push_str(",crop=320:180:0:'12*floor((t+1)/2)'");
    assert_eq!(times("opening-scroll", &source), [1.0]);
}

#[test]
fn many_small_additions_keep_the_final_result_within_budget() {
    let source = "color=c=black:s=320x180:r=5:d=10,\
        drawbox=x=10:y=80:w=32:h=20:c=white:t=fill,\
        drawbox=x=50:y=80:w=10:h=20:c=white:t=2:enable='gte(t,2)',\
        drawbox=x=64:y=80:w=10:h=20:c=white:t=2:enable='gte(t,4)',\
        drawbox=x=78:y=80:w=10:h=20:c=white:t=2:enable='gte(t,6)',\
        drawbox=x=92:y=80:w=10:h=20:c=white:t=2:enable='gte(t,8)'";
    let selected = times("bounded-edits", source);
    assert_eq!(selected.len(), 3);
    assert_eq!(selected.last(), Some(&8.0));
}

#[test]
fn a_distinct_opening_command_is_not_lost_while_the_first_shot_settles() {
    let source = "color=c=white:s=320x180:r=5:d=9,\
        drawbox=x=10:y=80:w=120:h=20:c=black:t=2:enable='lt(t,1)',\
        drawbox=x=10:y=80:w=64:h=20:c=black:t=2:enable='between(t,1,2.9)',\
        drawbox=x=10:y=80:w=32:h=20:c=black:t=2:enable='gte(t,3)'";
    assert_eq!(times("opening-edit", source), [0.0, 1.0, 3.0]);
}

#[test]
fn a_small_suffix_is_distinct_from_the_original_and_the_next_command() {
    // At thumbnail scale the two extra strokes are each three pixels
    // wide and two tall. The left and right edges alone look like noise.
    let source = "color=c=black:s=320x180:r=5:d=8,\
        drawbox=x=10:y=80:w=100:h=16:c=white:t=2:enable='lt(t,6)',\
        drawbox=x=116:y=92:w=6:h=4:c=white:t=fill:enable='between(t,2,5.9)',\
        drawbox=x=126:y=92:w=6:h=4:c=white:t=fill:enable='between(t,2,5.9)',\
        drawbox=x=10:y=80:w=40:h=16:c=white:t=2:enable='gte(t,6)'";
    assert_eq!(times("small-suffix", source), [0.0, 2.0, 6.0]);
}
