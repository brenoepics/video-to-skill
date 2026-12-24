use super::*;

#[test]
fn reject_codec_drift_caret_and_scattered_noise() {
    let base = vec![0; PIXELS];
    let mut sample = vec![30; PIXELS];
    assert_eq!(score(&base, &sample), 0);
    for row in sample.chunks_mut(WIDTH).take(17) {
        row[..6].fill(255);
    }
    assert_eq!(score(&base, &sample), 0);
    sample.fill(0);
    for row in sample.chunks_mut(WIDTH).step_by(12) {
        for p in row.iter_mut().step_by(12) {
            *p = 255;
        }
    }
    assert_eq!(score(&base, &sample), 0);
    sample.fill(0);
    sample[PIXELS - 95..].fill(31);
    assert_eq!(score(&base, &sample), 95);
}

#[test]
fn later_ties_rank_first_but_output_is_chronological() {
    let mut opt = Options { cap: 3, ..DEFAULT };
    let frames: Vec<_> = [0, 255, 0, 255, 0, 255]
        .into_iter()
        .flat_map(|luma| std::iter::repeat_n(luma, PIXELS))
        .collect();
    assert_eq!(scan(&frames[..], opt).unwrap(), [3, 4, 5]);
    opt.after_change = true;
    assert_eq!(scan(&frames[..], opt).unwrap(), [3, 4, 5]);
    opt.cap = 1;
    assert_eq!(scan(&frames[..], opt).unwrap(), [5]);
}

#[test]
fn strongest_edit_beats_a_later_smaller_change() {
    let opt = Options { cap: 2, ..DEFAULT };
    let mut frames = vec![0; PIXELS * 3];
    frames[PIXELS..].fill(255);
    frames[2 * PIXELS..2 * PIXELS + 100].fill(0);
    assert_eq!(scan(&frames[..], opt).unwrap(), [0, 2]);
    assert_eq!(scan(&frames[..PIXELS], opt).unwrap(), [0]);
}

#[test]
fn threshold_and_direction_control_a_brief_edit() {
    let mut frames = vec![0; PIXELS * 4];
    frames[PIXELS..PIXELS + 95].fill(255);
    assert_eq!(scan(&frames[..], DEFAULT).unwrap(), [0, 1, 3]);
    assert_eq!(
        scan(
            &frames[..],
            Options {
                after_change: true,
                ..DEFAULT
            }
        )
        .unwrap(),
        [1, 2, 3]
    );
    assert_eq!(
        scan(
            &frames[..],
            Options {
                min_pixels: 96,
                ..DEFAULT
            }
        )
        .unwrap(),
        [3]
    );
    assert!(scan(&frames[..PIXELS - 1], DEFAULT).is_err());
    assert!(scan(&frames[..0], DEFAULT).is_err());
}
