//! Timeline coverage for GUI recordings. Score stable, visually distinct
//! states within each time interval rather than letting one busy segment
//! consume the image budget.
use std::io::{BufRead, BufReader, Read};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

use anyhow::{ensure, Context, Result};
use serde::Serialize;

use super::{
    sample::{THUMB_H, THUMB_W},
    scroll, settled,
};
use crate::tools::Toolchain;

#[derive(Debug, Clone, Copy, clap::Args)]
pub struct Options {
    /// Number of equal time intervals
    #[arg(long, default_value_t = DEFAULT.cap, value_parser = clap::value_parser!(u8).range(1..=60))]
    pub cap: u8,
    /// Minimum sampling rate. Short clips target at least three samples per interval.
    #[arg(long, default_value_t = DEFAULT.hz, value_parser = clap::value_parser!(u8).range(1..=60))]
    pub hz: u8,
    /// Maximum JPEG width
    #[arg(long, default_value_t = DEFAULT.width, value_parser = clap::value_parser!(u16).range(128..=4096))]
    pub width: u16,
}

const DEFAULT: Options = Options {
    cap: 8,
    hz: 5,
    width: 768,
};

/// Preserve any existing coverage sidecar on repeated extraction.
pub fn save_sidecar(tools: &Toolchain, media: &Path, bundle: &Path) -> Result<PathBuf> {
    settled::write_sidecar(bundle, "coverage", |dir| select(tools, media, dir, DEFAULT))
}

#[derive(Debug, Serialize)]
pub struct Evidence {
    #[serde(flatten)]
    frame: settled::Evidence,
    /// Inferred viewport direction since the previous selected image.
    #[serde(skip_serializing_if = "Option::is_none")]
    scroll: Option<&'static str>,
}

struct Sample {
    index: u64,
    time: f64,
    pixels: Vec<u8>,
    score: f64,
}

// Stop once the decision is known. Most GUI changes touch a handful
// of rows, while scrolling and cuts cross the threshold almost immediately.
fn changed(a: &[u8], b: &[u8], threshold: usize) -> bool {
    let mut count = 0;
    for (row, other) in a
        .as_chunks::<THUMB_W>()
        .0
        .iter()
        .zip(b.as_chunks::<THUMB_W>().0)
    {
        if row == other {
            continue;
        }
        for (&p, &q) in row.iter().zip(other) {
            if p.abs_diff(q) > 24 {
                count += 1;
                if count >= threshold {
                    return true;
                }
            }
        }
    }
    false
}

fn scan(
    mut pixels: impl Read,
    mut stamps: impl BufRead,
    duration: f64,
    opt: Options,
) -> Result<Vec<Sample>> {
    let interval = duration / f64::from(opt.cap);
    let mut winners: Vec<Sample> = Vec::new();
    let mut best: Option<Sample> = None;
    let mut prev = vec![0; THUMB_W * THUMB_H];
    let mut current = prev.clone();
    let mut last_bin = 0;
    let mut since = 0.0;
    let mut line = String::new();
    for index in 0_u64.. {
        line.clear();
        if stamps.read_line(&mut line)? == 0 {
            break;
        }
        let (_, pts) = line.split_once("pts:").context("missing sample PTS")?;
        let time = pts
            .split_whitespace()
            .next()
            .context("invalid PTS")?
            .parse::<f64>()?
            / 1_000_000.;
        line.clear();
        stamps.read_line(&mut line)?;
        ensure!(line.trim() == "vts=1", "invalid frame marker");
        pixels.read_exact(&mut current)?;
        #[allow(clippy::cast_possible_truncation, clippy::cast_sign_loss)]
        let bin = ((time / interval).floor() as u8).min(opt.cap - 1);
        ensure!(
            time.is_finite() && bin >= last_bin,
            "non-monotone sample stream"
        );
        if bin != last_bin {
            if let Some(old) = best.take() {
                winners.push(old);
            }
            last_bin = bin;
        }
        if index == 0 || changed(&prev, &current, 30) {
            since = time;
        }
        let first = bin == 0 && opt.cap > 1;
        let last = bin + 1 == opt.cap && opt.cap > 1;
        let phase = time / interval - f64::from(bin);
        let target = if first {
            0.08
        } else if last {
            0.96
        } else {
            0.50
        };
        let novelty = if winners
            .last()
            .is_some_and(|old| changed(&old.pixels, &current, 35))
        {
            1.
        } else {
            0.
        };
        let dwell = ((time - since) / 0.55).clamp(0., 1.);
        let proximity = 1. - (phase - target).abs();
        let score = if first || last {
            proximity + 0.10 * dwell
        } else {
            0.60 * proximity + 0.30 * dwell + 0.45 * novelty
        };
        if best.as_ref().is_none_or(|old| score > old.score) {
            best = Some(Sample {
                index,
                time,
                pixels: current.clone(),
                score,
            });
        }
        std::mem::swap(&mut prev, &mut current);
    }
    if let Some(old) = best {
        winners.push(old);
    }
    ensure!(!winners.is_empty(), "no sampled frames");
    Ok(winners)
}

fn duration(tools: &Toolchain, media: &Path) -> Result<f64> {
    let probe = Command::new(&tools.ffprobe)
        .args([
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=duration:format=duration",
            "-of",
            "csv=p=0",
        ])
        .arg(media)
        .output()?;
    ensure!(probe.status.success(), "could not probe video duration");
    std::str::from_utf8(&probe.stdout)?
        .lines()
        .filter_map(|s| s.trim().parse::<f64>().ok())
        .find(|d| d.is_finite() && *d > 0.)
        .context("unknown video duration")
}

pub fn select(tools: &Toolchain, media: &Path, out: &Path, opt: Options) -> Result<Vec<Evidence>> {
    ensure!(
        (1..=60).contains(&opt.cap)
            && (1..=60).contains(&opt.hz)
            && (128..=4096).contains(&opt.width),
        "invalid coverage options"
    );
    let media = media.canonicalize()?;
    ensure!(media.is_file(), "expected local video");
    let duration = duration(tools, &media)?;
    let rate = f64::from(opt.hz).max(f64::from(opt.cap) * 3. / duration);
    let bins = format!("select='isnan(prev_selected_t)+gt(floor(t*{rate}+0.000001),floor(prev_selected_t*{rate}+0.000001))'");
    // The metadata filter writes one marker directly to fd 2 before
    // each raw thumbnail on fd 1. Disable logs on the metadata channel,
    // disable frame reordering in the encoder and flush on each frame.
    let filter = format!(
        r"{bins},scale={THUMB_W}:{THUMB_H},format=gray,settb=AVTB,metadata=mode=add:key=vts:value=1,metadata=mode=print:key=vts:file='pipe\:2':direct=1"
    );
    let mut child = settled::decoder(tools, &media)
        .args([
            "-v",
            "quiet",
            "-vf",
            &filter,
            "-f",
            "rawvideo",
            "-flush_packets",
            "1",
            "-",
        ])
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;
    let pixels = child.stdout.take().context("missing sample output")?;
    let stamps = child.stderr.take().context("missing PTS output")?;
    let result = scan(pixels, BufReader::new(stamps), duration, opt);
    if result.is_err() {
        let _ = child.kill();
    }
    let status = child.wait()?;
    let picks = result?;
    ensure!(status.success(), "coverage analysis failed");
    let indices: Vec<_> = picks.iter().map(|s| s.index).collect();
    let frames = settled::export_picks(tools, &media, Some(out), &bins, &indices, opt.width)?;
    ensure!(
        frames
            .iter()
            .zip(&picks)
            .all(|(f, p)| (f.timestamp_secs - p.time).abs() < 0.000_001),
        "video timestamps changed during evidence export"
    );
    Ok(frames
        .into_iter()
        .enumerate()
        .map(|(i, frame)| {
            let scroll = if i == 0 {
                None
            } else {
                match scroll::scroll_shift(&picks[i - 1].pixels, &picks[i].pixels) {
                    Some(shift) if shift > 1 => Some("down"),
                    Some(shift) if shift < -1 => Some("up"),
                    _ => None,
                }
            };
            Evidence { frame, scroll }
        })
        .collect())
}

#[cfg(test)]
mod tests;
