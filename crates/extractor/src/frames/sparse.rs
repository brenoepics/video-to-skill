//! Extra evidence for short clips with fewer than three keyframes.
//! Work on the thumbnails we already decoded. A glyph can add several
//! sharp edges without changing enough SSIM windows to start a state.

use super::analyze::State;
use super::sample::{SampledFrame, THUMB_W};
use super::scroll::scroll_shift;
use super::{hash, Keyframe, FRAMES_DIR};

const BUDGET: usize = 3;
const MIN_EDGES: usize = 16;

/// Count substantial changes to horizontal contrast. Differencing
/// neighbouring pixels cancels a uniform brightness shift. At 160x90,
/// two edges eight pixels tall can represent one terminal character.
fn changed_edges(a: &[u8], b: &[u8]) -> usize {
    a.as_chunks::<THUMB_W>()
        .0
        .iter()
        .zip(b.as_chunks::<THUMB_W>().0)
        .map(|(row_a, row_b)| {
            row_a
                .windows(2)
                .zip(row_b.windows(2))
                .filter(|(p, q)| {
                    let before = i16::from(p[1]) - i16::from(p[0]);
                    let after = i16::from(q[1]) - i16::from(q[0]);
                    before.abs_diff(after) >= 48
                })
                .count()
        })
        .sum()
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
