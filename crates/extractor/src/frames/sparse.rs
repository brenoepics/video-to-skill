//! Extra evidence for short clips with fewer than three keyframes.
//! Work on the thumbnails we already decoded. A glyph can add several
//! sharp edges without changing enough SSIM windows to start a state.

use super::analyze::State;
use super::sample::{SampledFrame, THUMB_W};
use super::scroll::scroll_shift;

const BUDGET: usize = 3;

/// Count substantial changes to horizontal contrast. Differencing
/// neighbouring pixels cancels a uniform brightness shift. At 160x90,
/// two edges eight pixels tall can represent one terminal character.
fn changed_edges(a: &[u8], b: &[u8]) -> usize {
    a.chunks_exact(THUMB_W)
        .zip(b.chunks_exact(THUMB_W))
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
    if states.is_empty() || states.len() >= BUDGET {
        return Vec::new();
    }
    let mut chosen: Vec<_> = states.iter().map(|s| s.evidence).collect();
    for i in (1..frames.len()).rev() {
        if chosen.contains(&i) {
            continue;
        }
        let before = frames[i - 1].luma();
        let after = frames[i].luma();
        // Reject isolated noise, widespread motion and vertical scrolls.
        if !(16..=after.len() / 16).contains(&changed_edges(before, after))
            || chosen
                .iter()
                .any(|&j| changed_edges(frames[j].luma(), after) < 16)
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
