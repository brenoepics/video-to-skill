use super::*;
use std::fmt::Write;

fn select_levels(levels: &[u8]) -> Result<Vec<u64>> {
    let mut pixels = Vec::new();
    let mut stamps = String::new();
    for (i, &v) in levels.iter().enumerate() {
        pixels.extend(std::iter::repeat_n(v, THUMB_W * THUMB_H));
        writeln!(stamps, "frame:{i} pts:{} pts_time:0\nvts=1", i * 200_000)?;
    }
    Ok(scan(
        &pixels[..],
        stamps.as_bytes(),
        3.,
        Options { cap: 3, ..DEFAULT },
    )?
    .into_iter()
    .map(|s| s.index)
    .collect())
}

#[test]
fn a_distinct_state_beats_the_repeated_midpoint() {
    let levels = [0, 0, 0, 0, 0, 0, 0, 0, 255, 255, 0, 0, 0, 0, 0];
    assert_eq!(select_levels(&levels).unwrap(), [0, 8, 14]);
}

#[test]
fn static_intervals_are_preserved_and_empty_ones_are_skipped() {
    assert_eq!(select_levels(&[1; 15]).unwrap(), [0, 7, 14]);
    assert_eq!(select_levels(&[1; 3]).unwrap(), [0]);
}

#[test]
fn truncated_pixels_or_timestamps_fail_closed() {
    let stamp = b"frame:0 pts:0 pts_time:0\nvts=1\n";
    assert!(scan(&[][..], &stamp[..], 1., DEFAULT).is_err());
    assert!(scan(&[][..], &stamp[..15], 1., DEFAULT).is_err());
    assert!(scan(&[][..], &[][..], 1., DEFAULT).is_err());
}

#[test]
fn dwell_breaks_ties_between_visually_distinct_frames() {
    // The samples on either side of the interval midpoint are equally
    // close. The second has already held for another 200 ms.
    let levels = [0, 0, 0, 0, 0, 0, 0, 255, 255, 255, 0, 0, 0, 0, 0];
    assert_eq!(select_levels(&levels).unwrap(), [0, 8, 14]);
}
