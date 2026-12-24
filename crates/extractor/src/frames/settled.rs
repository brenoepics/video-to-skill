//! Opt-in terminal evidence. Preserve the last readable sample before a
//! large local edit, plus the final sample. No OCR, audio or task metadata.
use std::cmp::Reverse;
use std::collections::BinaryHeap;
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

use anyhow::{ensure, Context, Result};
use serde::Serialize;

use crate::tools::Toolchain;

const WIDTH: usize = 480;
const PIXELS: usize = WIDTH * 270;
const TILE: usize = 12;

#[derive(Debug, Clone, Copy, clap::Args)]
pub struct Options {
    /// Maximum JPEG count, including the final sample
    #[arg(long, default_value_t = DEFAULT.cap, value_parser = clap::value_parser!(u8).range(1..=60))]
    pub cap: u8,
    /// Analyze the first source frame in each occupied time bin (bins/second)
    #[arg(long, default_value_t = DEFAULT.hz, value_parser = clap::value_parser!(u8).range(1..=60))]
    pub hz: u8,
    /// Minimum changed pixels in a 480x270 grayscale sample
    #[arg(long, default_value_t = DEFAULT.min_pixels, value_parser = clap::value_parser!(u32).range(1..=129600))]
    pub min_pixels: u32,
    /// Keep the first sample after each change instead (ablation)
    #[arg(long)]
    pub after_change: bool,
}

const DEFAULT: Options = Options {
    cap: 8,
    hz: 10,
    min_pixels: 95,
    after_change: false,
};

/// Save opt-in evidence next to a normal extraction. Repeated extractions
/// use a fresh directory, preserving images referenced by previous runs.
pub fn save_sidecar(tools: &Toolchain, media: &Path, bundle: &Path) -> Result<PathBuf> {
    let mut dir = bundle.join("settled");
    let mut suffix = 2_u64;
    while dir.try_exists()? {
        dir = bundle.join(format!("settled-{suffix}"));
        suffix += 1;
    }
    let frames = select(tools, media, Some(&dir), DEFAULT)?;
    let file = std::fs::File::create_new(dir.join("frames.json"))?;
    serde_json::to_writer_pretty(file, &frames)?;
    Ok(dir)
}

#[derive(Debug, Serialize)]
pub struct Evidence {
    pub timestamp_secs: f64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub path: Option<String>,
}

// Only count pixels with substantial luminance differences. Require
// spatial support beyond a blinking caret and density within one tile.
fn score(a: &[u8], b: &[u8]) -> u32 {
    let (mut left, mut top, mut right, mut bottom) = (WIDTH, PIXELS / WIDTH, 0, 0);
    let mut counts = [0_u8; PIXELS.div_ceil(WIDTH * TILE) * (WIDTH / TILE)];
    let mut count = 0;
    let mut dense = false;
    // Typical screen edits touch a few rows. Skip rows that match byte for byte.
    for (y, (row, other)) in a
        .as_chunks::<WIDTH>()
        .0
        .iter()
        .zip(b.as_chunks::<WIDTH>().0)
        .enumerate()
    {
        if row == other {
            continue;
        }
        for (x, (&p, &q)) in row.iter().zip(other).enumerate() {
            if p.abs_diff(q) > 30 {
                left = left.min(x);
                right = right.max(x);
                top = top.min(y);
                bottom = bottom.max(y);
                count += 1;
                let tile = &mut counts[(y / TILE) * (WIDTH / TILE) + x / TILE];
                *tile += 1;
                dense |= *tile >= 12;
            }
        }
    }
    if dense && (right - left >= 12 || bottom - top >= 18) {
        count
    } else {
        0
    }
}

// The min-heap discards weaker, then earlier candidates. Keep one spare
// because the after-change control can nominate the final sample twice.
fn scan(mut stream: impl BufRead, opt: Options) -> Result<Vec<u64>> {
    let mut best = BinaryHeap::new();
    let cap = usize::from(opt.cap);
    let mut prev = vec![0; PIXELS];
    let mut next = vec![0; PIXELS];
    let mut n = 0_u64;
    while !stream.fill_buf()?.is_empty() {
        stream.read_exact(&mut next).context("truncated sample")?;
        if n > 0 {
            let change = score(&prev, &next);
            if change >= opt.min_pixels {
                let index = if opt.after_change { n } else { n - 1 };
                best.push(Reverse((change, index)));
                if best.len() > cap {
                    best.pop();
                }
            }
        }
        n += 1;
        std::mem::swap(&mut prev, &mut next);
    }
    ensure!(n > 0, "no video samples decoded");
    let mut indices: Vec<_> = best
        .into_sorted_vec()
        .into_iter()
        .map(|Reverse((_, i))| i)
        .filter(|&i| i != n - 1)
        .take(cap - 1)
        .collect();
    indices.sort_unstable();
    indices.push(n - 1);
    Ok(indices)
}

fn decoder(tools: &Toolchain, media: &Path) -> Command {
    let mut cmd = Command::new(&tools.ffmpeg);
    cmd.args([
        "-nostdin",
        "-n",
        "-v",
        "error",
        "-xerror",
        "-threads",
        "1",
        "-filter_threads",
        "1",
        "-i",
    ])
    .arg(media)
    .args([
        "-map",
        "0:v:0",
        "-threads:v",
        "1",
        "-fps_mode",
        "passthrough",
    ]);
    cmd
}

/// Read the source twice. Pass one streams two reusable pixel buffers.
/// Pass two selects the same sample ordinals and emits their actual PTS
/// alongside JPEGs, avoiding frame-rate estimates and inexact VFR seeks.
pub fn select(
    tools: &Toolchain,
    media: &Path,
    out: Option<&Path>,
    opt: Options,
) -> Result<Vec<Evidence>> {
    ensure!(
        (1..=60).contains(&opt.cap)
            && (1..=60).contains(&opt.hz)
            && (1..=129_600).contains(&opt.min_pixels),
        "invalid settled options"
    );
    let media = media.canonicalize().context("opening local video")?;
    ensure!(media.is_file(), "expected a local video file");
    let bins = format!("select='isnan(prev_selected_t)+gt(floor(t*{0}+0.000001),floor(prev_selected_t*{0}+0.000001))'", opt.hz);
    let mut child = decoder(tools, &media)
        .args([
            "-vf",
            &format!("{bins},scale=480:270,format=gray"),
            "-f",
            "rawvideo",
            "-",
        ])
        .stdout(Stdio::piped())
        .spawn()
        .context("starting settled analysis")?;
    let pipe = child.stdout.take().context("missing ffmpeg output")?;
    let result = scan(BufReader::new(pipe), opt);
    if result.is_err() {
        let _ = child.kill();
    }
    let status = child.wait()?;
    ensure!(status.success(), "ffmpeg analysis failed: {status}");
    let indices = result?;
    let picks = indices
        .iter()
        .map(|n| format!("eq(n,{n})"))
        .collect::<Vec<_>>()
        .join("+");
    let filter = format!("{bins},select='{picks}',settb=AVTB,metadata=mode=add:key=vts:value=1,metadata=mode=print:key=vts:file=-");
    let mut export = decoder(tools, &media);
    export.args(["-frames:v", &indices.len().to_string()]);
    if let Some(dir) = out {
        std::fs::create_dir(dir).context("creating new evidence directory")?;
        export.current_dir(dir).args([
            "-vf",
            &format!("{filter},scale='min(1024,iw)':-2"),
            "-q:v",
            "3",
            "frame-%03d.jpg",
        ]);
    } else {
        export.args(["-vf", &filter, "-f", "null", "-"]);
    }
    let output = export
        .stderr(Stdio::inherit())
        .output()
        .context("exporting settled evidence")?;
    ensure!(output.status.success(), "ffmpeg evidence export failed");
    let mut evidence = Vec::new();
    for line in std::str::from_utf8(&output.stdout)?.lines() {
        if let Some((_, rest)) = line.split_once("pts:") {
            let micros: f64 = rest
                .split_whitespace()
                .next()
                .context("missing timestamp")?
                .parse()?;
            ensure!(micros.is_finite(), "invalid timestamp");
            let filename = format!("frame-{:03}.jpg", evidence.len() + 1);
            if let Some(dir) = out {
                ensure!(dir.join(&filename).is_file(), "missing {filename}");
            }
            evidence.push(Evidence {
                timestamp_secs: micros / 1_000_000.0,
                path: out.map(|_| filename),
            });
        }
    }
    ensure!(
        evidence.len() == indices.len(),
        "incomplete timestamp export"
    );
    Ok(evidence)
}

#[cfg(test)]
mod tests {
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
}
