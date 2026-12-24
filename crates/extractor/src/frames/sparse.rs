//! Extra evidence for short clips with fewer than three keyframes.
//! Work on the thumbnails we already decoded. A glyph can add several
//! sharp edges without changing enough SSIM windows to start a state.

use super::analyze::State;
use super::sample::{SampledFrame, THUMB_W};
use super::scroll::scroll_shift;
use super::{hash, Keyframe, FRAMES_DIR};

const BUDGET: usize = 3;
const MIN_EDGES: usize = 16;

/// Differencing neighbouring pixels cancels a uniform brightness shift.
fn edge_changed(a0: u8, a1: u8, b0: u8, b1: u8) -> bool {
    let before = i16::from(a1) - i16::from(a0);
    let after = i16::from(b1) - i16::from(b0);
    before.abs_diff(after) >= 48
}

/// At 160x90, two edges eight pixels tall can represent one character.
/// Shorter strokes can still have distinct tops and bottoms. Only scan
/// vertically for borderline edits, leaving idle and dense frames cheap.
fn changed_edges(a: &[u8], b: &[u8]) -> usize {
    let horizontal: usize = a
        .as_chunks::<THUMB_W>()
        .0
        .iter()
        .zip(b.as_chunks::<THUMB_W>().0)
        .map(|(row_a, row_b)| {
            row_a
                .windows(2)
                .zip(row_b.windows(2))
                .filter(|(p, q)| edge_changed(p[0], p[1], q[0], q[1]))
                .count()
        })
        .sum();
    if !(MIN_EDGES / 2..MIN_EDGES).contains(&horizontal) {
        return horizontal;
    }
    // A one-pixel-wide blinking caret adds only two vertical edges.
    let needed = (MIN_EDGES - horizontal).max(4);
    let vertical = (THUMB_W..a.len())
        .filter(|&i| edge_changed(a[i - THUMB_W], a[i], b[i - THUMB_W], b[i]))
        .take(needed)
        .count();
    if vertical == needed {
        MIN_EDGES
    } else {
        horizontal
    }
}

/// Return extra sample indices in chronological order. Search backwards
/// so the onset of the final result gets first use of the spare slots.
pub(super) fn supplements(frames: &[SampledFrame], states: &[State]) -> Vec<usize> {
    if frames.len() < 2 || states.is_empty() || states.len() >= BUDGET {
        return Vec::new();
    }
    let mut chosen: Vec<_> = states.iter().map(|s| s.evidence).collect();
    for i in (0..frames.len()).rev() {
        if chosen.contains(&i) {
            continue;
        }
        // The first command may disappear before the opening shot
        // settles. Judge it by the outgoing transition, still checking
        // scroll in playback order and deduplicating the candidate itself.
        let transition = i.max(1);
        let before = frames[transition - 1].luma();
        let after = frames[transition].luma();
        let candidate = frames[i].luma();
        // Reject isolated noise, widespread motion and vertical scrolls.
        if !(MIN_EDGES..=after.len() / 16).contains(&changed_edges(before, after))
            || chosen
                .iter()
                .any(|&j| changed_edges(frames[j].luma(), candidate) < MIN_EDGES)
            || scroll_shift(before, after).is_some()
        {
            continue;
        }
        chosen.push(i);
        if chosen.len() == BUDGET {
            break;
        }
    }
    let mut extra = chosen.split_off(states.len());
    extra.reverse();
    extra
}

/// A short clip uses the same bounded image paths as periodic evidence.
/// A shot can start before its main evidence, so include its start.
pub(super) fn for_shot(
    index: usize,
    frames: &[SampledFrame],
    range: std::ops::Range<usize>,
    extra: &[usize],
) -> Vec<Keyframe> {
    extra
        .iter()
        .filter(|i| range.contains(i))
        .enumerate()
        .map(|(k, &i)| Keyframe {
            timestamp_secs: frames[i].timestamp_secs,
            path: format!("{FRAMES_DIR}/shot{index:03}-k{:02}.jpg", k + 1),
            native_path: None,
            hash: format!("{:016x}", hash::thumbnail_hash(frames[i].luma())),
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::{changed_edges, MIN_EDGES, THUMB_W};

    #[test]
    fn a_narrow_caret_alone_cannot_use_vertical_support() {
        let blank = vec![0; THUMB_W * 9];
        let mut caret = blank.clone();
        for y in 1..8 {
            caret[y * THUMB_W + 12] = 255;
        }
        // Fourteen sides plus two tips would reach the threshold.
        assert!(changed_edges(&blank, &caret) < MIN_EDGES);
    }
}
